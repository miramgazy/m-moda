using System.Drawing;
using System.Drawing.Printing;
using MmodaPrintAgent.Models;

namespace MmodaPrintAgent.Services;

public static class WindowsPrinterDriver
{
    public static List<string> GetInstalledPrinters()
    {
        var result = new List<string>();
        try
        {
            foreach (string printer in PrinterSettings.InstalledPrinters)
            {
                result.Add(printer);
            }
        }
        catch
        {
            // Ignore errors if print spooler is unavailable
        }
        return result;
    }

    public static bool PrinterExists(string printerName)
    {
        if (string.IsNullOrWhiteSpace(printerName))
        {
            return false;
        }
        return GetInstalledPrinters()
            .Any(p => p.Equals(printerName, StringComparison.OrdinalIgnoreCase));
    }

    public static Task PrintReceiptAsync(OrderModel order, AgentConfig config)
    {
        return Task.Run(() =>
        {
            string printerName = ResolvePrinterName(config.WindowsPrinterName);
            List<string> lines = ReceiptFormatter.BuildReceiptLines(
                order,
                config.ReceiptCharsPerLine,
                useAsciiCurrency: false
            );

            using var doc = new PrintDocument();
            doc.DocumentName = $"MMODA Receipt {order.OrderNumber}";
            doc.PrinterSettings.PrinterName = printerName;

            int lineIndex = 0;
            doc.PrintPage += (_, e) =>
            {
                if (e.Graphics is null)
                {
                    e.HasMorePages = false;
                    return;
                }

                float fontSize = config.ReceiptCharsPerLine <= 34 ? 9.5f : 8.5f;
                using var font = new Font("Consolas", fontSize, FontStyle.Regular);
                using var boldFont = new Font("Consolas", fontSize, FontStyle.Bold);
                using var brush = new SolidBrush(Color.Black);

                float lineHeight = font.GetHeight(e.Graphics) + 2f;
                float y = 8f;
                float maxY = e.PageBounds.Height > 100 ? e.PageBounds.Height - 16f : float.MaxValue;

                while (lineIndex < lines.Count)
                {
                    string line = lines[lineIndex];
                    bool isBold =
                        line.Contains("MEDINA MODA", StringComparison.Ordinal)
                        || line.Contains("ЗАКАЗ №", StringComparison.Ordinal)
                        || line.StartsWith("ИТОГО:", StringComparison.Ordinal);

                    e.Graphics.DrawString(line, isBold ? boldFont : font, brush, 4f, y);
                    y += lineHeight;
                    lineIndex++;

                    if (y + lineHeight > maxY && lineIndex < lines.Count)
                    {
                        e.HasMorePages = true;
                        return;
                    }
                }

                e.HasMorePages = false;
            };

            doc.Print();

            // Optional RAW ESC/POS QR code and paper cut (for thermal receipt printers)
            var rawTail = new List<byte>();
            if (config.PrintQrCode)
            {
                rawTail.AddRange(ReceiptFormatter.BuildEscPosQrCommands(order.OrderNumber));
            }
            if (config.CutPaper)
            {
                rawTail.AddRange(ReceiptFormatter.BuildEscPosCutCommand());
            }

            if (rawTail.Count > 0)
            {
                // Best-effort RAW commands (virtual PDF/XPS printers safely ignore RAW ESC/POS)
                try
                {
                    RawPrinterHelper.SendBytesToPrinter(printerName, rawTail.ToArray());
                }
                catch
                {
                    // Ignore RAW tail failure after text page succeeded
                }
            }
        });
    }

    internal static string ResolvePrinterName(string configuredName)
    {
        if (!string.IsNullOrWhiteSpace(configuredName) && PrinterExists(configuredName))
        {
            return configuredName;
        }

        var installed = GetInstalledPrinters();
        if (installed.Count == 0)
        {
            throw new InvalidOperationException("В Windows не найдено ни одного установленного принтера.");
        }

        if (!string.IsNullOrWhiteSpace(configuredName))
        {
            throw new InvalidOperationException($"Принтер «{configuredName}» не найден в системе.");
        }

        return installed[0];
    }
}
