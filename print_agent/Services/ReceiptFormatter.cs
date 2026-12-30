using System.Globalization;
using System.Text;
using MmodaPrintAgent.Models;

namespace MmodaPrintAgent.Services;

public static class ReceiptFormatter
{
    private static readonly CultureInfo RuCulture = CultureInfo.GetCultureInfo("ru-RU");

    public static string FormatMoney(decimal amount)
    {
        return string.Format(RuCulture, "{0:N0} ₸", Math.Round(amount, 0));
    }

    public static string FormatMoneyAscii(decimal amount)
    {
        // CP866 thermal printers do not have the Unicode tenge sign '₸', so use 'тг'
        return string.Format(RuCulture, "{0:N0} тг", Math.Round(amount, 0));
    }

    public static List<string> BuildReceiptLines(OrderModel order, int maxWidth, bool useAsciiCurrency = false)
    {
        int width = Math.Clamp(maxWidth, 24, 64);
        string eqLine = new('=', width);
        string dashLine = new('-', width);
        string Money(decimal v) => useAsciiCurrency ? FormatMoneyAscii(v) : FormatMoney(v);

        var lines = new List<string>
        {
            eqLine,
            CenterText("MEDINA MODA", width),
            CenterText($"ЗАКАЗ №{order.OrderNumber}", width),
            CenterText(order.CreatedAt.ToLocalTime().ToString("dd.MM.yyyy HH:mm"), width),
            eqLine,
        };

        lines.AddRange(WrapText($"Клиент: {order.CustomerName}", width));
        lines.AddRange(WrapText($"Телефон: {order.CustomerPhone}", width));
        lines.Add(dashLine);
        lines.Add("Товары:");

        if (order.Items.Count == 0)
        {
            lines.Add("  (нет позиций)");
        }
        else
        {
            int idx = 1;
            foreach (var item in order.Items)
            {
                var variants = new List<string>();
                if (!string.IsNullOrWhiteSpace(item.SelectedColor))
                {
                    variants.Add(item.SelectedColor.Trim());
                }
                if (!string.IsNullOrWhiteSpace(item.SelectedSize))
                {
                    variants.Add($"р.{item.SelectedSize.Trim()}");
                }

                string variantSuffix = variants.Count > 0 ? $" ({string.Join(", ", variants)})" : string.Empty;
                string title = $"{idx}. {item.ProductName} [{item.ProductArticle}]{variantSuffix}";
                lines.AddRange(WrapText(title, width));
                lines.AddRange(WrapText($"   {item.Quantity} шт. x {Money(item.ProductPrice)} = {Money(item.TotalPrice)}", width));
                idx++;
            }
        }

        lines.Add(dashLine);
        lines.AddRange(WrapText($"Получение: {order.DeliveryTypeDisplay}", width));
        if (order.DeliveryCost > 0)
        {
            lines.AddRange(WrapText($"Доставка: {Money(order.DeliveryCost)}", width));
        }

        if (!string.IsNullOrWhiteSpace(order.DeliveryCity))
        {
            lines.Add("Город:");
            lines.AddRange(WrapText(order.DeliveryCity, width));
        }
        if (!string.IsNullOrWhiteSpace(order.DeliveryAddress))
        {
            lines.Add("Адрес:");
            lines.AddRange(WrapText(order.DeliveryAddress, width));
        }
        if (!string.IsNullOrWhiteSpace(order.DeliveryPostalCode))
        {
            lines.AddRange(WrapText($"Индекс: {order.DeliveryPostalCode}", width));
        }

        lines.Add(dashLine);
        lines.AddRange(WrapText($"Товары: {Money(order.ItemsTotal)}", width));
        if (order.DeliveryCost > 0)
        {
            lines.AddRange(WrapText($"Доставка: {Money(order.DeliveryCost)}", width));
        }
        lines.AddRange(WrapText($"ИТОГО: {Money(order.TotalAmount)}", width));
        lines.Add(eqLine);
        lines.Add(CenterText("Спасибо за покупку!", width));

        return lines;
    }

    public static List<string> WrapText(string text, int maxWidth)
    {
        var result = new List<string>();
        if (string.IsNullOrWhiteSpace(text))
        {
            return result;
        }

        int width = Math.Max(12, maxWidth);
        foreach (string rawLine in text.Replace("\r\n", "\n").Split('\n'))
        {
            string trimmed = rawLine.Trim();
            if (trimmed.Length <= width)
            {
                result.Add(trimmed);
                continue;
            }

            string[] words = trimmed.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            var current = new StringBuilder();

            foreach (string word in words)
            {
                if (current.Length + word.Length + (current.Length > 0 ? 1 : 0) > width)
                {
                    if (current.Length > 0)
                    {
                        result.Add(current.ToString());
                        current.Clear();
                    }

                    if (word.Length > width)
                    {
                        for (int i = 0; i < word.Length; i += width)
                        {
                            result.Add(word.Substring(i, Math.Min(width, word.Length - i)));
                        }
                    }
                    else
                    {
                        current.Append(word);
                    }
                }
                else
                {
                    if (current.Length > 0)
                    {
                        current.Append(' ');
                    }
                    current.Append(word);
                }
            }

            if (current.Length > 0)
            {
                result.Add(current.ToString());
            }
        }

        return result;
    }

    public static string CenterText(string text, int width)
    {
        if (text.Length >= width)
        {
            return text;
        }
        int pad = (width - text.Length) / 2;
        return new string(' ', pad) + text;
    }

    public static byte[] BuildEscPosQrCommands(string data)
    {
        if (string.IsNullOrWhiteSpace(data))
        {
            return Array.Empty<byte>();
        }

        byte[] dataBytes = Encoding.ASCII.GetBytes(data);
        var commands = new List<byte>();

        // Center alignment
        commands.AddRange(new byte[] { 0x1B, 0x61, 0x01 });
        // QR Model 2
        commands.AddRange(new byte[] { 0x1D, 0x28, 0x6B, 0x04, 0x00, 0x31, 0x41, 0x32, 0x00 });
        // Module size (6)
        commands.AddRange(new byte[] { 0x1D, 0x28, 0x6B, 0x03, 0x00, 0x31, 0x43, 0x06 });
        // Error correction level L (0x30)
        commands.AddRange(new byte[] { 0x1D, 0x28, 0x6B, 0x03, 0x00, 0x31, 0x45, 0x30 });

        // Store QR data
        int storeLen = dataBytes.Length + 3;
        byte pL = (byte)(storeLen & 0xFF);
        byte pH = (byte)((storeLen >> 8) & 0xFF);
        commands.AddRange(new byte[] { 0x1D, 0x28, 0x6B, pL, pH, 0x31, 0x50, 0x30 });
        commands.AddRange(dataBytes);

        // Print QR symbol
        commands.AddRange(new byte[] { 0x1D, 0x28, 0x6B, 0x03, 0x00, 0x31, 0x51, 0x30 });
        commands.AddRange(new byte[] { 0x0A, 0x0A });
        // Restore left alignment
        commands.AddRange(new byte[] { 0x1B, 0x61, 0x00 });

        return commands.ToArray();
    }

    public static byte[] BuildEscPosCutCommand()
    {
        // Feed 4 lines (ESC d 4) + GS V 66 0 partial cut (reliable on Epson / Xprinter)
        return new byte[] { 0x1B, 0x64, 0x04, 0x1D, 0x56, 0x42, 0x00 };
    }
}
