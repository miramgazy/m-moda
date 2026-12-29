using System.Text.Json.Serialization;

namespace MmodaPrintAgent.Models;

public sealed class AgentConfig
{
    public string AgentId { get; set; } = Guid.NewGuid().ToString("N");
    public string AgentName { get; set; } = $"Касса ({Environment.MachineName})";

    // PostgreSQL connection settings
    public string DbHost { get; set; } = "localhost";
    public int DbPort { get; set; } = 5432;
    public string DbName { get; set; } = "mmoda";
    public string DbUser { get; set; } = "mmoda";

    /// <summary>
    /// Encrypted base64 password stored via Windows DPAPI.
    /// </summary>
    public string EncryptedDbPassword { get; set; } = string.Empty;

    [JsonIgnore]
    public string DbPassword { get; set; } = string.Empty;

    /// <summary>
    /// Prefer | Require | Disable
    /// </summary>
    public string DbSslMode { get; set; } = "Prefer";

    // Printer connection & mode
    /// <summary>
    /// "windows" (USB / OS driver) or "network" (TCP IP:Port)
    /// </summary>
    public string PrinterType { get; set; } = "windows";
    public string WindowsPrinterName { get; set; } = string.Empty;
    public string NetworkPrinterIp { get; set; } = "192.168.1.100";
    public int NetworkPrinterPort { get; set; } = 9100;

    /// <summary>
    /// "receipt" (default thermal receipt) or "label" (label printer with mm dimensions)
    /// </summary>
    public string PrintMode { get; set; } = "receipt";

    // Receipt printer options
    public int ReceiptCharsPerLine { get; set; } = 32;
    public bool CutPaper { get; set; } = true;

    // Label printer options (used when PrintMode == "label")
    public int LabelWidthMm { get; set; } = 75;
    public int LabelHeightMm { get; set; } = 120;
    public int LabelMarginMm { get; set; } = 2;
    public int LabelGapMm { get; set; } = 2;
    public bool LabelLandscape { get; set; } = false;

    // Common print & agent behavior
    public bool PrintQrCode { get; set; } = true;
    public bool AutoPrintEnabled { get; set; } = false;
    public int PollIntervalSeconds { get; set; } = 5;
    public int HeartbeatIntervalSeconds { get; set; } = 15;
    public bool StartMinimizedToTray { get; set; } = false;
    public bool StartWithWindows { get; set; } = false;

    [JsonIgnore]
    public string EffectivePrinterName =>
        PrinterType == "network"
            ? $"{NetworkPrinterIp}:{NetworkPrinterPort}"
            : WindowsPrinterName;

    [JsonIgnore]
    public string FormattedLabelSize =>
        PrintMode == "label"
            ? $"{LabelWidthMm}×{LabelHeightMm} мм" + (LabelLandscape ? " (альб.)" : "")
            : string.Empty;

    public bool HasDbSettings =>
        !string.IsNullOrWhiteSpace(DbHost)
        && DbPort > 0
        && !string.IsNullOrWhiteSpace(DbName)
        && !string.IsNullOrWhiteSpace(DbUser);
}
