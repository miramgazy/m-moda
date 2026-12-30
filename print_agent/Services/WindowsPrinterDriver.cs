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

            using Bitmap? qrBitmap = config.PrintQrCode && !string.IsNullOrWhiteSpace(order.OrderNumber)
                ? LabelPrinterDriver.GenerateQrBitmap(order.OrderNumber)
                : null;

            using var doc = new PrintDocument();
            doc.DocumentName = $"MMODA Receipt {order.OrderNumber}";
            doc.PrinterSettings.PrinterName = printerName;

            int lineIndex = 0;
            bool qrDrawn = qrBitmap is null;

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

                float textWidth = lines.Count > 0 ? e.Graphics.MeasureString(lines[0], font).Width : 180f;
                float pageUsableWidth = e.PageBounds.Width > 80 ? e.PageBounds.Width - 8f : textWidth;
                float receiptWidth = Math.Min(textWidth, pageUsableWidth);
                if (receiptWidth < 80f)
                {
                    receiptWidth = pageUsableWidth;
                }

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

                // Render QR code directly inside the same PrintDocument (iiko-style single job),
                // avoiding a second RAW ESC/POS job that causes extra paper cuts and split output.
                if (!qrDrawn && qrBitmap is not null)
                {
                    float targetQrSize = config.ReceiptCharsPerLine <= 34 ? 115f : 140f;
                    float qrSize = Math.Clamp(Math.Min(targetQrSize, receiptWidth * 0.72f), 72f, 160f);
                    float captionHeight = lineHeight;
                    float neededHeight = 10f + qrSize + 4f + captionHeight + 12f;

                    if (y + neededHeight > maxY && y > 30f)
                    {
                        e.HasMorePages = true;
                        return;
                    }

                    float qrX = Math.Max(4f, 4f + (receiptWidth - qrSize) / 2f);
                    e.Graphics.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.NearestNeighbor;
                    e.Graphics.PixelOffsetMode = System.Drawing.Drawing2D.PixelOffsetMode.Half;
                    e.Graphics.DrawImage(qrBitmap, qrX, y + 8f, qrSize, qrSize);

                    using var captionFont = new Font("Consolas", Math.Max(7.5f, fontSize - 1f), FontStyle.Regular);
                    using var sf = new StringFormat { Alignment = StringAlignment.Center };
                    var captionRect = new RectangleF(4f, y + 8f + qrSize + 4f, receiptWidth, captionHeight);
                    e.Graphics.DrawString(order.OrderNumber, captionFont, brush, captionRect, sf);

                    qrDrawn = true;
                }

                e.HasMorePages = false;
            };

            doc.Print();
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
