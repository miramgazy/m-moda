using System.Net.Sockets;
using System.Text;
using MmodaPrintAgent.Models;

namespace MmodaPrintAgent.Services;

/// <summary>
/// Network TCP (IP:9100) printer driver supporting both:
/// - ESC/POS receipt printers (CP866 + native QR + paper cut)
/// - TSPL2 network label printers (SIZE/GAP/CODEPAGE 866/TEXT/QRCODE/PRINT)
/// </summary>
public static class NetworkEscPosDriver
{
    static NetworkEscPosDriver()
    {
        Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
    }

    public static async Task PrintAsync(OrderModel order, AgentConfig config, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(config.NetworkPrinterIp))
        {
            throw new InvalidOperationException("Не указан IP-адрес сетевого принтера.");
        }

        int port = config.NetworkPrinterPort > 0 ? config.NetworkPrinterPort : 9100;
        byte[] payload = config.PrintMode == "label"
            ? BuildTsplLabelPayload(order, config)
            : BuildEscPosReceiptPayload(order, config);

        using var tcp = new TcpClient();
        using var connectCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
        connectCts.CancelAfter(TimeSpan.FromSeconds(8));

        await tcp.ConnectAsync(config.NetworkPrinterIp.Trim(), port, connectCts.Token);
        await using NetworkStream stream = tcp.GetStream();
        await stream.WriteAsync(payload, connectCts.Token);
        await stream.FlushAsync(connectCts.Token);
    }

    private static byte[] BuildEscPosReceiptPayload(OrderModel order, AgentConfig config)
    {
        Encoding cp866 = Encoding.GetEncoding(866);
        var bytes = new List<byte>();

        // ESC @ (init printer) + ESC t 17 (select PC866 Cyrillic codepage)
        bytes.AddRange(new byte[] { 0x1B, 0x40, 0x1B, 0x74, 0x11 });

        List<string> lines = ReceiptFormatter.BuildReceiptLines(
            order,
            config.ReceiptCharsPerLine,
            useAsciiCurrency: true
        );

        foreach (string line in lines)
        {
            bool isBold =
                line.Contains("MEDINA MODA", StringComparison.Ordinal)
                || line.Contains("ЗАКАЗ №", StringComparison.Ordinal)
                || line.StartsWith("ИТОГО:", StringComparison.Ordinal);

            if (isBold)
            {
                bytes.AddRange(new byte[] { 0x1B, 0x45, 0x01 }); // Bold ON
            }

            bytes.AddRange(cp866.GetBytes(line + "\n"));

            if (isBold)
            {
                bytes.AddRange(new byte[] { 0x1B, 0x45, 0x00 }); // Bold OFF
            }
        }

        if (config.PrintQrCode)
        {
            bytes.AddRange(ReceiptFormatter.BuildEscPosQrCommands(order.OrderNumber));
        }

        if (config.CutPaper)
        {
            bytes.AddRange(ReceiptFormatter.BuildEscPosCutCommand());
        }
        else
        {
            bytes.AddRange(new byte[] { 0x0A, 0x0A, 0x0A });
        }

        return bytes.ToArray();
    }

    private static byte[] BuildTsplLabelPayload(OrderModel order, AgentConfig config)
    {
        Encoding cp866 = Encoding.GetEncoding(866);
        int widthMm = Math.Clamp(config.LabelWidthMm, 20, 210);
        int heightMm = Math.Clamp(config.LabelHeightMm, 20, 300);
        int gapMm = Math.Clamp(config.LabelGapMm, 0, 15);
        int marginDots = Math.Clamp(config.LabelMarginMm, 1, 15) * 8; // 203 dpi ≈ 8 dots/mm
        int heightDots = heightMm * 8;

        int maxChars = Math.Max(20, (widthMm - config.LabelMarginMm * 2) * 8 / 12);
        List<string> lines = ReceiptFormatter.BuildReceiptLines(order, maxChars, useAsciiCurrency: true);

        var sb = new StringBuilder();
        sb.AppendLine($"SIZE {widthMm} mm, {heightMm} mm");
        sb.AppendLine($"GAP {gapMm} mm, 0 mm");
        sb.AppendLine("DIRECTION 1");
        sb.AppendLine("CODEPAGE 866");
        sb.AppendLine("CLS");

        int y = marginDots;
        int lineStep = 26;
        int qrReserve = config.PrintQrCode ? 140 : 16;

        foreach (string line in lines)
        {
            if (y + lineStep > heightDots - qrReserve)
            {
                break;
            }
            string escaped = line.Replace("\"", "'");
            sb.AppendLine($"TEXT {marginDots},{y},\"2\",0,1,1,\"{escaped}\"");
            y += lineStep;
        }

        if (config.PrintQrCode && y + 100 <= heightDots)
        {
            string qrEscaped = order.OrderNumber.Replace("\"", "'");
            sb.AppendLine($"QRCODE {marginDots},{y + 8},M,4,A,0,\"{qrEscaped}\"");
        }

        sb.AppendLine("PRINT 1,1");
        return cp866.GetBytes(sb.ToString());
    }
}
