using System.Drawing;
using System.Drawing.Printing;
using MmodaPrintAgent.Models;
using QRCoder;

namespace MmodaPrintAgent.Services;

/// <summary>
/// Renders order waybills onto thermal label printers (Xprinter, TSC, Zebra, Godex, etc.)
/// using exact millimeter PaperSize, adaptive typography, graphical QR code (no ESC/POS required),
/// and automatic multi-label pagination when an order has many items.
/// </summary>
public static class LabelPrinterDriver
{
    private sealed record LabelLine(string Text, bool Bold, bool Center = false, float Scale = 1.0f);

    public static Task PrintLabelAsync(OrderModel order, AgentConfig config, bool isTestPrint = false)
    {
        return Task.Run(() =>
        {
            string printerName = WindowsPrinterDriver.ResolvePrinterName(config.WindowsPrinterName);

            int widthMm = Math.Clamp(config.LabelWidthMm, 20, 210);
            int heightMm = Math.Clamp(config.LabelHeightMm, 20, 300);
            int marginMm = Math.Clamp(config.LabelMarginMm, 0, 15);

            // PaperSize dimensions are in hundredths of an inch (1 inch = 25.4 mm)
            int widthHundredths = (int)Math.Round(widthMm / 25.4 * 100.0);
            int heightHundredths = (int)Math.Round(heightMm / 25.4 * 100.0);

            using var doc = new PrintDocument();
            doc.DocumentName = $"MMODA Label {order.OrderNumber}";
            doc.PrinterSettings.PrinterName = printerName;

            var paperSize = new PaperSize($"Label_{widthMm}x{heightMm}mm", widthHundredths, heightHundredths);
            doc.DefaultPageSettings.PaperSize = paperSize;
            doc.DefaultPageSettings.Landscape = config.LabelLandscape;
            doc.DefaultPageSettings.Margins = new Margins(0, 0, 0, 0);

            int effectiveWidthMm = config.LabelLandscape ? heightMm : widthMm;
            float baseFontSize = effectiveWidthMm switch
            {
                <= 60 => 6.8f,
                <= 80 => 8.2f,
                _ => 9.5f,
            };

            int charsPerLine = Math.Max(20, (int)Math.Floor((effectiveWidthMm - marginMm * 2) / (baseFontSize * 0.22f)));
            List<LabelLine> allLines = BuildLabelLines(order, charsPerLine);

            using Bitmap? qrBitmap = config.PrintQrCode ? GenerateQrBitmap(order.OrderNumber) : null;

            // Pre-paginate lines so we can display "Этикетка X / N" when an order spans multiple labels
            List<List<LabelLine>> pages = PaginateLines(
                allLines,
                effectiveWidthMm,
                config.LabelLandscape ? widthMm : heightMm,
                marginMm,
                baseFontSize,
                hasQr: qrBitmap is not null
            );

            int currentPage = 0;
            doc.PrintPage += (_, e) =>
            {
                if (e.Graphics is null)
                {
                    e.HasMorePages = false;
                    return;
                }

                e.Graphics.PageUnit = GraphicsUnit.Millimeter;

                float pageW = config.LabelLandscape ? heightMm : widthMm;
                float pageH = config.LabelLandscape ? widthMm : heightMm;
                float contentW = Math.Max(10f, pageW - marginMm * 2f);

                if (isTestPrint)
                {
                    using var borderPen = new Pen(Color.Black, 0.3f) { DashStyle = System.Drawing.Drawing2D.DashStyle.Dash };
                    e.Graphics.DrawRectangle(borderPen, marginMm, marginMm, contentW, Math.Max(10f, pageH - marginMm * 2f));
                }

                float y = marginMm + 0.5f;
                using var brush = new SolidBrush(Color.Black);

                var pageLines = pages[currentPage];
                foreach (var line in pageLines)
                {
                    using var font = new Font(
                        "Arial",
                        baseFontSize * line.Scale,
                        line.Bold ? FontStyle.Bold : FontStyle.Regular,
                        GraphicsUnit.Point
                    );

                    float lineH = font.GetHeight(e.Graphics) + 0.45f;
                    var rect = new RectangleF(marginMm, y, contentW, lineH + 0.5f);
                    using var sf = new StringFormat
                    {
                        Alignment = line.Center ? StringAlignment.Center : StringAlignment.Near,
                        Trimming = StringTrimming.EllipsisCharacter,
                        FormatFlags = StringFormatFlags.NoWrap,
                    };

                    e.Graphics.DrawString(line.Text, font, brush, rect, sf);
                    y += lineH;
                }

                bool isLastPage = currentPage == pages.Count - 1;

                // Draw QR code on the last page if enabled
                if (isLastPage && qrBitmap is not null)
                {
                    float footerReserveMm = pages.Count > 1 ? 4.5f : 1.0f;
                    float remainingH = pageH - marginMm - footerReserveMm - y;
                    float qrSizeMm = Math.Min(Math.Min(contentW * 0.55f, remainingH - 1f), 26f);

                    if (qrSizeMm >= 10f)
                    {
                        float qrX = marginMm + (contentW - qrSizeMm) / 2f;
                        e.Graphics.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.NearestNeighbor;
                        e.Graphics.DrawImage(qrBitmap, qrX, y + 0.5f, qrSizeMm, qrSizeMm);
                    }
                }

                // Multi-label indicator
                if (pages.Count > 1)
                {
                    using var footerFont = new Font("Arial", Math.Max(6f, baseFontSize - 1f), FontStyle.Bold, GraphicsUnit.Point);
                    string pageBadge = $"Этикетка {currentPage + 1} / {pages.Count}";
                    float footerY = pageH - marginMm - footerFont.GetHeight(e.Graphics);
                    var footerRect = new RectangleF(marginMm, footerY, contentW, footerFont.GetHeight(e.Graphics) + 0.5f);
                    using var sf = new StringFormat { Alignment = StringAlignment.Far };
                    e.Graphics.DrawString(pageBadge, footerFont, brush, footerRect, sf);
                }

                currentPage++;
                e.HasMorePages = currentPage < pages.Count;
            };

            doc.Print();
        });
    }

    private static List<LabelLine> BuildLabelLines(OrderModel order, int maxChars)
    {
        string sep = new('-', Math.Min(maxChars, 48));
        var lines = new List<LabelLine>
        {
            new("MEDINA MODA", Bold: true, Center: true, Scale: 1.15f),
            new($"ЗАКАЗ №{order.OrderNumber}", Bold: true, Center: true, Scale: 1.05f),
            new(order.CreatedAt.ToLocalTime().ToString("dd.MM.yyyy HH:mm"), Bold: false, Center: true, Scale: 0.9f),
            new(sep, Bold: false),
        };

        foreach (string l in ReceiptFormatter.WrapText($"Клиент: {order.CustomerName}", maxChars))
        {
            lines.Add(new LabelLine(l, Bold: true));
        }
        foreach (string l in ReceiptFormatter.WrapText($"Тел: {order.CustomerPhone}", maxChars))
        {
            lines.Add(new LabelLine(l, Bold: false));
        }

        lines.Add(new LabelLine(sep, Bold: false));

        int idx = 1;
        foreach (var item in order.Items)
        {
            var variantParts = new List<string>();
            if (!string.IsNullOrWhiteSpace(item.SelectedColor)) variantParts.Add(item.SelectedColor.Trim());
            if (!string.IsNullOrWhiteSpace(item.SelectedSize)) variantParts.Add($"р.{item.SelectedSize.Trim()}");
            string variant = variantParts.Count > 0 ? $" ({string.Join(", ", variantParts)})" : string.Empty;

            string title = $"{idx}. {item.ProductName} [{item.ProductArticle}]{variant}";
            foreach (string l in ReceiptFormatter.WrapText(title, maxChars))
            {
                lines.Add(new LabelLine(l, Bold: false));
            }
            lines.Add(new LabelLine($"   {item.Quantity} шт. = {ReceiptFormatter.FormatMoney(item.TotalPrice)}", Bold: false, Scale: 0.95f));
            idx++;
        }

        lines.Add(new LabelLine(sep, Bold: false));
        lines.Add(new LabelLine($"Получение: {order.DeliveryTypeDisplay}", Bold: true));

        var addressParts = new List<string>();
        if (!string.IsNullOrWhiteSpace(order.DeliveryCity)) addressParts.Add(order.DeliveryCity);
        if (!string.IsNullOrWhiteSpace(order.DeliveryPostalCode)) addressParts.Add(order.DeliveryPostalCode);
        if (!string.IsNullOrWhiteSpace(order.DeliveryAddress)) addressParts.Add(order.DeliveryAddress);
        string fullAddress = string.Join(", ", addressParts);

        foreach (string l in ReceiptFormatter.WrapText(fullAddress, maxChars))
        {
            lines.Add(new LabelLine(l, Bold: false));
        }

        lines.Add(new LabelLine(sep, Bold: false));
        if (order.DeliveryCost > 0)
        {
            lines.Add(new LabelLine($"Доставка: {ReceiptFormatter.FormatMoney(order.DeliveryCost)}", Bold: false));
        }
        lines.Add(new LabelLine($"ИТОГО: {ReceiptFormatter.FormatMoney(order.TotalAmount)}", Bold: true, Scale: 1.05f));

        return lines;
    }

    private static List<List<LabelLine>> PaginateLines(
        List<LabelLine> lines,
        int pageWidthMm,
        int pageHeightMm,
        int marginMm,
        float baseFontSizePt,
        bool hasQr)
    {
        // Convert approximate line height from points to millimeters (1 pt = 0.3528 mm, * 1.35 line spacing)
        float baseLineHeightMm = baseFontSizePt * 0.3528f * 1.4f + 0.45f;
        float usableHeightMm = Math.Max(15f, pageHeightMm - marginMm * 2f - 4.5f);
        float qrReserveMm = hasQr ? Math.Min(pageWidthMm * 0.42f, 22f) : 0f;

        var pages = new List<List<LabelLine>>();
        var current = new List<LabelLine>();
        float usedHeight = 0f;

        foreach (var line in lines)
        {
            float h = baseLineHeightMm * line.Scale;
            if (current.Count > 0 && usedHeight + h > usableHeightMm)
            {
                pages.Add(current);
                current = new List<LabelLine>();
                usedHeight = 0f;
            }
            current.Add(line);
            usedHeight += h;
        }

        if (current.Count > 0)
        {
            // If QR code does not fit on the last page, add a dedicated tail page for it
            if (hasQr && qrReserveMm >= 12f && usedHeight + qrReserveMm > usableHeightMm)
            {
                pages.Add(current);
                pages.Add(new List<LabelLine>
                {
                    new("MEDINA MODA", Bold: true, Center: true),
                    new(lines.Count > 1 ? lines[1].Text : string.Empty, Bold: true, Center: true),
                });
            }
            else
            {
                pages.Add(current);
            }
        }

        if (pages.Count == 0)
        {
            pages.Add(new List<LabelLine>());
        }

        return pages;
    }

    internal static Bitmap GenerateQrBitmap(string content)
    {
        using var generator = new QRCodeGenerator();
        using var qrData = generator.CreateQrCode(content, QRCodeGenerator.ECCLevel.M);
        using var pngQr = new PngByteQRCode(qrData);
        byte[] pngBytes = pngQr.GetGraphic(8);
        using var ms = new MemoryStream(pngBytes);
        using var temp = new Bitmap(ms);
        return new Bitmap(temp);
    }
}
