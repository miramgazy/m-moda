using Npgsql;
using MmodaPrintAgent.Models;

namespace MmodaPrintAgent.Services;

public sealed class DatabaseService
{
    public const string AppVersion = "2.0.0";

    public static string SanitizeHost(string rawHost)
    {
        string host = (rawHost ?? string.Empty).Trim();
        if (string.IsNullOrEmpty(host))
        {
            return string.Empty;
        }

        if (host.StartsWith("https://", StringComparison.OrdinalIgnoreCase))
        {
            host = host["https://".Length..];
        }
        else if (host.StartsWith("http://", StringComparison.OrdinalIgnoreCase))
        {
            host = host["http://".Length..];
        }

        int slashIdx = host.IndexOf('/');
        if (slashIdx >= 0)
        {
            host = host[..slashIdx];
        }

        return host.Trim();
    }

    public static string BuildConnectionString(AgentConfig config)
    {
        var sslMode = config.DbSslMode switch
        {
            "Require" => SslMode.Require,
            "Disable" => SslMode.Disable,
            _ => SslMode.Prefer,
        };

        var builder = new NpgsqlConnectionStringBuilder
        {
            Host = SanitizeHost(config.DbHost),
            Port = config.DbPort > 0 ? config.DbPort : 5432,
            Database = config.DbName.Trim(),
            Username = config.DbUser.Trim(),
            Password = config.DbPassword,
            SslMode = sslMode,
            Timeout = 8,
            CommandTimeout = 15,
            ApplicationName = "MmodaPrintAgent",
        };

        return builder.ConnectionString;
    }

    public async Task<(bool Ok, string Message)> TestConnectionAsync(AgentConfig config, CancellationToken ct = default)
    {
        if (!config.HasDbSettings)
        {
            return (false, "Заполните Host, Port, Database и User.");
        }

        try
        {
            await using var conn = new NpgsqlConnection(BuildConnectionString(config));
            await conn.OpenAsync(ct);

            await using var cmd = new NpgsqlCommand(
                """
                SELECT
                    version(),
                    to_regclass('public.orders') IS NOT NULL,
                    to_regclass('public.order_items') IS NOT NULL,
                    to_regclass('public.print_agents') IS NOT NULL
                """,
                conn
            );

            await using var reader = await cmd.ExecuteReaderAsync(ct);
            if (!await reader.ReadAsync(ct))
            {
                return (false, "Не удалось получить ответ от PostgreSQL.");
            }

            string pgVersion = reader.GetString(0).Split(',')[0];
            bool hasOrders = reader.GetBoolean(1);
            bool hasItems = reader.GetBoolean(2);
            bool hasAgents = reader.GetBoolean(3);

            if (!hasOrders || !hasItems || !hasAgents)
            {
                var missing = new List<string>();
                if (!hasOrders) missing.Add("orders");
                if (!hasItems) missing.Add("order_items");
                if (!hasAgents) missing.Add("print_agents");
                return (
                    false,
                    $"Подключение к {pgVersion} успешно, но отсутствуют таблицы: {string.Join(", ", missing)}. Выполните python manage.py migrate на бэкенде."
                );
            }

            return (true, $"Подключение успешно ({pgVersion}). Все таблицы MMODA v2 найдены.");
        }
        catch (Exception ex)
        {
            return (false, $"Ошибка подключения к PostgreSQL: {ex.Message}");
        }
    }

    public async Task SendHeartbeatAsync(
        AgentConfig config,
        string status,
        string lastError,
        bool incrementPrinted = false,
        CancellationToken ct = default)
    {
        if (!config.HasDbSettings)
        {
            return;
        }

        await using var conn = new NpgsqlConnection(BuildConnectionString(config));
        await conn.OpenAsync(ct);

        string sql = incrementPrinted
            ? """
              INSERT INTO print_agents (
                  id, agent_id, name, hostname, app_version, status,
                  printer_type, print_mode, label_size, printer_name,
                  auto_print_enabled, qr_enabled,
                  last_heartbeat_at, last_printed_at, printed_count, last_error,
                  created_at, updated_at
              ) VALUES (
                  @id, @agent_id, @name, @hostname, @app_version, @status,
                  @printer_type, @print_mode, @label_size, @printer_name,
                  @auto_print_enabled, @qr_enabled,
                  NOW(), NOW(), 1, @last_error,
                  NOW(), NOW()
              )
              ON CONFLICT (agent_id) DO UPDATE SET
                  name = EXCLUDED.name,
                  hostname = EXCLUDED.hostname,
                  app_version = EXCLUDED.app_version,
                  status = EXCLUDED.status,
                  printer_type = EXCLUDED.printer_type,
                  print_mode = EXCLUDED.print_mode,
                  label_size = EXCLUDED.label_size,
                  printer_name = EXCLUDED.printer_name,
                  auto_print_enabled = EXCLUDED.auto_print_enabled,
                  qr_enabled = EXCLUDED.qr_enabled,
                  last_heartbeat_at = NOW(),
                  last_printed_at = NOW(),
                  printed_count = print_agents.printed_count + 1,
                  last_error = EXCLUDED.last_error,
                  updated_at = NOW();
              """
            : """
              INSERT INTO print_agents (
                  id, agent_id, name, hostname, app_version, status,
                  printer_type, print_mode, label_size, printer_name,
                  auto_print_enabled, qr_enabled,
                  last_heartbeat_at, printed_count, last_error,
                  created_at, updated_at
              ) VALUES (
                  @id, @agent_id, @name, @hostname, @app_version, @status,
                  @printer_type, @print_mode, @label_size, @printer_name,
                  @auto_print_enabled, @qr_enabled,
                  NOW(), 0, @last_error,
                  NOW(), NOW()
              )
              ON CONFLICT (agent_id) DO UPDATE SET
                  name = EXCLUDED.name,
                  hostname = EXCLUDED.hostname,
                  app_version = EXCLUDED.app_version,
                  status = EXCLUDED.status,
                  printer_type = EXCLUDED.printer_type,
                  print_mode = EXCLUDED.print_mode,
                  label_size = EXCLUDED.label_size,
                  printer_name = EXCLUDED.printer_name,
                  auto_print_enabled = EXCLUDED.auto_print_enabled,
                  qr_enabled = EXCLUDED.qr_enabled,
                  last_heartbeat_at = NOW(),
                  last_error = EXCLUDED.last_error,
                  updated_at = NOW();
              """;

        await using var cmd = new NpgsqlCommand(sql, conn);
        cmd.Parameters.AddWithValue("id", Guid.NewGuid());
        cmd.Parameters.AddWithValue("agent_id", config.AgentId);
        cmd.Parameters.AddWithValue("name", string.IsNullOrWhiteSpace(config.AgentName) ? "Агент печати" : config.AgentName.Trim());
        cmd.Parameters.AddWithValue("hostname", Environment.MachineName);
        cmd.Parameters.AddWithValue("app_version", AppVersion);
        cmd.Parameters.AddWithValue("status", status);
        cmd.Parameters.AddWithValue("printer_type", config.PrinterType);
        cmd.Parameters.AddWithValue("print_mode", config.PrintMode);
        cmd.Parameters.AddWithValue("label_size", config.FormattedLabelSize);
        cmd.Parameters.AddWithValue("printer_name", config.EffectivePrinterName);
        cmd.Parameters.AddWithValue("auto_print_enabled", config.AutoPrintEnabled);
        cmd.Parameters.AddWithValue("qr_enabled", config.PrintQrCode);
        cmd.Parameters.AddWithValue("last_error", lastError ?? string.Empty);

        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task SetOfflineAsync(AgentConfig config)
    {
        if (!config.HasDbSettings)
        {
            return;
        }

        try
        {
            using var cts = new CancellationTokenSource(TimeSpan.FromSeconds(4));
            await using var conn = new NpgsqlConnection(BuildConnectionString(config));
            await conn.OpenAsync(cts.Token);

            await using var cmd = new NpgsqlCommand(
                "UPDATE print_agents SET status = 'offline', updated_at = NOW() WHERE agent_id = @agent_id",
                conn
            );
            cmd.Parameters.AddWithValue("agent_id", config.AgentId);
            await cmd.ExecuteNonQueryAsync(cts.Token);
        }
        catch
        {
            // Ignore errors on app shutdown
        }
    }

    public async Task<OrderModel?> ProcessNextPendingOrderAsync(
        AgentConfig config,
        IReadOnlyCollection<Guid> excludedIds,
        Func<OrderModel, Task> printAction,
        CancellationToken ct = default)
    {
        await using var conn = new NpgsqlConnection(BuildConnectionString(config));
        await conn.OpenAsync(ct);
        await using var tx = await conn.BeginTransactionAsync(ct);

        Guid[] excludedArray = excludedIds.ToArray();

        const string selectSql = """
            SELECT id, order_number, customer_name, customer_phone, status,
                   delivery_type, delivery_cost, delivery_city,
                   delivery_postal_code, delivery_address,
                   items_total, total_amount, is_printed, printed_at,
                   reprint_requested, print_error, created_at
            FROM orders
            WHERE (is_printed = FALSE OR reprint_requested = TRUE)
              AND status <> 'cancelled'
              AND NOT (id = ANY(@excluded_ids))
            ORDER BY created_at ASC
            LIMIT 1
            FOR UPDATE SKIP LOCKED;
            """;

        OrderModel? order = null;
        await using (var cmd = new NpgsqlCommand(selectSql, conn, tx))
        {
            cmd.Parameters.AddWithValue("excluded_ids", excludedArray);
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            if (await reader.ReadAsync(ct))
            {
                order = ReadOrderRow(reader);
            }
        }

        if (order is null)
        {
            await tx.CommitAsync(ct);
            return null;
        }

        order.Items = await LoadOrderItemsAsync(conn, tx, order.Id, ct);

        try
        {
            await printAction(order);

            const string markPrintedSql = """
                UPDATE orders
                SET is_printed = TRUE,
                    printed_at = NOW(),
                    reprint_requested = FALSE,
                    print_error = '',
                    updated_at = NOW()
                WHERE id = @id;
                """;
            await using var upd = new NpgsqlCommand(markPrintedSql, conn, tx);
            upd.Parameters.AddWithValue("id", order.Id);
            await upd.ExecuteNonQueryAsync(ct);
            await tx.CommitAsync(ct);
            return order;
        }
        catch (Exception ex)
        {
            const string markErrorSql = """
                UPDATE orders
                SET print_error = @err,
                    updated_at = NOW()
                WHERE id = @id;
                """;
            await using var errCmd = new NpgsqlCommand(markErrorSql, conn, tx);
            errCmd.Parameters.AddWithValue("id", order.Id);
            errCmd.Parameters.AddWithValue("err", ex.Message);
            await errCmd.ExecuteNonQueryAsync(ct);
            await tx.CommitAsync(ct);
            throw new OrderPrintException(order, ex.Message, ex);
        }
    }

    public async Task<List<OrderModel>> FetchRecentOrdersAsync(AgentConfig config, int limit = 25, CancellationToken ct = default)
    {
        var orders = new List<OrderModel>();
        if (!config.HasDbSettings)
        {
            return orders;
        }

        await using var conn = new NpgsqlConnection(BuildConnectionString(config));
        await conn.OpenAsync(ct);

        const string sql = """
            SELECT id, order_number, customer_name, customer_phone, status,
                   delivery_type, delivery_cost, delivery_city,
                   delivery_postal_code, delivery_address,
                   items_total, total_amount, is_printed, printed_at,
                   reprint_requested, print_error, created_at
            FROM orders
            ORDER BY created_at DESC
            LIMIT @limit;
            """;

        await using var cmd = new NpgsqlCommand(sql, conn);
        cmd.Parameters.AddWithValue("limit", limit);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            orders.Add(ReadOrderRow(reader));
        }

        return orders;
    }

    public async Task<OrderModel?> FetchOrderWithItemsAsync(AgentConfig config, Guid orderId, CancellationToken ct = default)
    {
        await using var conn = new NpgsqlConnection(BuildConnectionString(config));
        await conn.OpenAsync(ct);

        const string sql = """
            SELECT id, order_number, customer_name, customer_phone, status,
                   delivery_type, delivery_cost, delivery_city,
                   delivery_postal_code, delivery_address,
                   items_total, total_amount, is_printed, printed_at,
                   reprint_requested, print_error, created_at
            FROM orders
            WHERE id = @id;
            """;

        OrderModel? order = null;
        await using (var cmd = new NpgsqlCommand(sql, conn))
        {
            cmd.Parameters.AddWithValue("id", orderId);
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            if (await reader.ReadAsync(ct))
            {
                order = ReadOrderRow(reader);
            }
        }

        if (order is not null)
        {
            order.Items = await LoadOrderItemsAsync(conn, null, order.Id, ct);
        }

        return order;
    }

    public async Task MarkOrderPrintedManualAsync(AgentConfig config, Guid orderId, CancellationToken ct = default)
    {
        await using var conn = new NpgsqlConnection(BuildConnectionString(config));
        await conn.OpenAsync(ct);
        await using var cmd = new NpgsqlCommand(
            """
            UPDATE orders
            SET is_printed = TRUE,
                printed_at = NOW(),
                reprint_requested = FALSE,
                print_error = '',
                updated_at = NOW()
            WHERE id = @id;
            """,
            conn
        );
        cmd.Parameters.AddWithValue("id", orderId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    private static async Task<List<OrderItemModel>> LoadOrderItemsAsync(
        NpgsqlConnection conn,
        NpgsqlTransaction? tx,
        Guid orderId,
        CancellationToken ct)
    {
        const string sql = """
            SELECT id, product_article, product_name, product_price,
                   quantity, selected_color, selected_size, total_price
            FROM order_items
            WHERE order_id = @order_id
            ORDER BY id ASC;
            """;

        var items = new List<OrderItemModel>();
        await using var cmd = new NpgsqlCommand(sql, conn, tx);
        cmd.Parameters.AddWithValue("order_id", orderId);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            items.Add(new OrderItemModel
            {
                Id = reader.GetGuid(0),
                ProductArticle = reader.GetString(1),
                ProductName = reader.GetString(2),
                ProductPrice = reader.GetDecimal(3),
                Quantity = reader.GetInt32(4),
                SelectedColor = reader.IsDBNull(5) ? string.Empty : reader.GetString(5),
                SelectedSize = reader.IsDBNull(6) ? string.Empty : reader.GetString(6),
                TotalPrice = reader.GetDecimal(7),
            });
        }
        return items;
    }

    private static OrderModel ReadOrderRow(NpgsqlDataReader reader)
    {
        return new OrderModel
        {
            Id = reader.GetGuid(0),
            OrderNumber = reader.GetString(1),
            CustomerName = reader.GetString(2),
            CustomerPhone = reader.GetString(3),
            Status = reader.GetString(4),
            DeliveryType = reader.GetString(5),
            DeliveryCost = reader.GetDecimal(6),
            DeliveryCity = reader.IsDBNull(7) ? string.Empty : reader.GetString(7),
            DeliveryPostalCode = reader.IsDBNull(8) ? string.Empty : reader.GetString(8),
            DeliveryAddress = reader.IsDBNull(9) ? string.Empty : reader.GetString(9),
            ItemsTotal = reader.GetDecimal(10),
            TotalAmount = reader.GetDecimal(11),
            IsPrinted = reader.GetBoolean(12),
            PrintedAt = reader.IsDBNull(13) ? null : reader.GetDateTime(13),
            ReprintRequested = reader.GetBoolean(14),
            PrintError = reader.IsDBNull(15) ? string.Empty : reader.GetString(15),
            CreatedAt = reader.GetDateTime(16),
        };
    }
}

public sealed class OrderPrintException : Exception
{
    public OrderModel Order { get; }

    public OrderPrintException(OrderModel order, string message, Exception inner)
        : base(message, inner)
    {
        Order = order;
    }
}
