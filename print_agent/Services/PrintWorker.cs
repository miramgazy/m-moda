using System.Collections.Concurrent;
using MmodaPrintAgent.Models;

namespace MmodaPrintAgent.Services;

public enum AgentRuntimeState
{
    Offline,
    OnlineReady,
    OnlinePaused,
    Error,
}

public sealed class PrintWorker : IDisposable
{
    private readonly DatabaseService _db;
    private readonly object _configLock = new();
    private readonly ConcurrentDictionary<Guid, DateTime> _failedCooldown = new();
    private AgentConfig _config;
    private CancellationTokenSource? _cts;
    private Task? _heartbeatTask;
    private Task? _pollTask;
    private string _lastError = string.Empty;
    private bool _dbConnected;

    public event Action<string>? LogReceived;
    public event Action<AgentRuntimeState, string>? StateChanged;
    public event Action<OrderModel>? OrderPrinted;

    public PrintWorker(DatabaseService db, AgentConfig initialConfig)
    {
        _db = db;
        _config = initialConfig;
    }

    public AgentConfig CurrentConfig
    {
        get
        {
            lock (_configLock)
            {
                return _config;
            }
        }
    }

    public void UpdateConfig(AgentConfig updated)
    {
        lock (_configLock)
        {
            _config = updated;
        }
        _failedCooldown.Clear();
        _ = SendImmediateHeartbeatAsync();
    }

    public void Start()
    {
        StopInternal();
        _cts = new CancellationTokenSource();
        CancellationToken ct = _cts.Token;

        _heartbeatTask = Task.Run(() => HeartbeatLoopAsync(ct), ct);
        _pollTask = Task.Run(() => PollOrdersLoopAsync(ct), ct);
        EmitLog("Агент печати запущен.");
    }

    public async Task StopAndMarkOfflineAsync()
    {
        StopInternal();
        await _db.SetOfflineAsync(CurrentConfig);
        NotifyState(AgentRuntimeState.Offline, "Агент остановлен");
    }

    public async Task SendImmediateHeartbeatAsync()
    {
        var cfg = CurrentConfig;
        if (!cfg.HasDbSettings)
        {
            _dbConnected = false;
            NotifyState(AgentRuntimeState.Offline, "Настройте подключение к PostgreSQL");
            return;
        }

        try
        {
            string status = string.IsNullOrEmpty(_lastError) ? "online" : "error";
            await _db.SendHeartbeatAsync(cfg, status, _lastError);
            if (!_dbConnected)
            {
                EmitLog($"Подключение к PostgreSQL ({cfg.DbHost}:{cfg.DbPort}/{cfg.DbName}) установлено.");
            }
            _dbConnected = true;
            EmitCurrentOnlineState(cfg);
        }
        catch (Exception ex)
        {
            _dbConnected = false;
            EmitLog($"Ошибка связи с БД (heartbeat): {ex.Message}");
            NotifyState(AgentRuntimeState.Offline, $"Нет связи с БД: {ex.Message}");
        }
    }

    public async Task PrintSingleOrderManuallyAsync(Guid orderId)
    {
        var cfg = CurrentConfig;
        var order = await _db.FetchOrderWithItemsAsync(cfg, orderId);
        if (order is null)
        {
            throw new InvalidOperationException("Заказ не найден в базе данных.");
        }

        await PrinterDispatcher.PrintOrderAsync(order, cfg, isTestPrint: false);
        await _db.MarkOrderPrintedManualAsync(cfg, order.Id);
        _lastError = string.Empty;
        await _db.SendHeartbeatAsync(cfg, "online", string.Empty, incrementPrinted: true);
        EmitLog($"Заказ №{order.OrderNumber} распечатан вручную ({cfg.EffectivePrinterName}).");
        OrderPrinted?.Invoke(order);
    }

    private async Task HeartbeatLoopAsync(CancellationToken ct)
    {
        await SendImmediateHeartbeatAsync();

        while (!ct.IsCancellationRequested)
        {
            try
            {
                int sec = Math.Clamp(CurrentConfig.HeartbeatIntervalSeconds, 5, 30);
                await Task.Delay(TimeSpan.FromSeconds(sec), ct);
                await SendImmediateHeartbeatAsync();
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (Exception ex)
            {
                EmitLog($"Ошибка цикла heartbeat: {ex.Message}");
            }
        }
    }

    private async Task PollOrdersLoopAsync(CancellationToken ct)
    {
        while (!ct.IsCancellationRequested)
        {
            var cfg = CurrentConfig;
            try
            {
                if (cfg.HasDbSettings && cfg.AutoPrintEnabled && _dbConnected)
                {
                    CleanupExpiredCooldowns();
                    var excluded = _failedCooldown.Keys.ToList();

                    OrderModel? printed = await _db.ProcessNextPendingOrderAsync(
                        cfg,
                        excluded,
                        async order =>
                        {
                            EmitLog($"Печать заказа №{order.OrderNumber} ({(cfg.PrintMode == "label" ? $"этикетка {cfg.FormattedLabelSize}" : "чек")}) на {cfg.EffectivePrinterName}...");
                            await PrinterDispatcher.PrintOrderAsync(order, cfg, isTestPrint: false, ct);
                        },
                        ct
                    );

                    if (printed is not null)
                    {
                        _lastError = string.Empty;
                        await _db.SendHeartbeatAsync(cfg, "online", string.Empty, incrementPrinted: true, ct);
                        EmitLog($"Заказ №{printed.OrderNumber} успешно распечатан.");
                        EmitCurrentOnlineState(cfg);
                        OrderPrinted?.Invoke(printed);
                        // Immediately check if another unprinted order is queued
                        continue;
                    }
                }
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (OrderPrintException pex)
            {
                _failedCooldown[pex.Order.Id] = DateTime.UtcNow.AddSeconds(30);
                _lastError = $"Заказ {pex.Order.OrderNumber}: {pex.Message}";
                EmitLog($"Ошибка печати заказа №{pex.Order.OrderNumber}: {pex.Message} (повтор через 30 сек.)");
                NotifyState(AgentRuntimeState.Error, _lastError);
                try
                {
                    await _db.SendHeartbeatAsync(cfg, "error", _lastError, ct: ct);
                }
                catch
                {
                    // Ignore secondary heartbeat failure
                }
            }
            catch (Exception ex)
            {
                _dbConnected = false;
                EmitLog($"Ошибка опроса заказов: {ex.Message}");
                NotifyState(AgentRuntimeState.Offline, $"Ошибка БД: {ex.Message}");
            }

            try
            {
                int pollSec = Math.Clamp(CurrentConfig.PollIntervalSeconds, 2, 60);
                await Task.Delay(TimeSpan.FromSeconds(pollSec), ct);
            }
            catch (OperationCanceledException)
            {
                break;
            }
        }
    }

    private void CleanupExpiredCooldowns()
    {
        DateTime now = DateTime.UtcNow;
        foreach (var kv in _failedCooldown)
        {
            if (kv.Value <= now)
            {
                _failedCooldown.TryRemove(kv.Key, out _);
            }
        }
    }

    private void EmitCurrentOnlineState(AgentConfig cfg)
    {
        if (!string.IsNullOrEmpty(_lastError))
        {
            NotifyState(AgentRuntimeState.Error, _lastError);
        }
        else if (cfg.AutoPrintEnabled)
        {
            string mode = cfg.PrintMode == "label" ? $"Этикетка {cfg.FormattedLabelSize}" : "Чек";
            NotifyState(AgentRuntimeState.OnlineReady, $"Онлайн • Автопечать ВКЛ ({mode})");
        }
        else
        {
            NotifyState(AgentRuntimeState.OnlinePaused, "Онлайн • Автопечать на паузе");
        }
    }

    private void EmitLog(string message) => LogReceived?.Invoke($"[{DateTime.Now:HH:mm:ss}] {message}");

    private void NotifyState(AgentRuntimeState state, string detail) => StateChanged?.Invoke(state, detail);

    private void StopInternal()
    {
        if (_cts is not null)
        {
            _cts.Cancel();
            _cts.Dispose();
            _cts = null;
        }
    }

    public void Dispose()
    {
        StopInternal();
    }
}
