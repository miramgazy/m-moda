using MmodaPrintAgent.Models;

namespace MmodaPrintAgent.Services;

public static class PrinterDispatcher
{
    public static async Task PrintOrderAsync(
        OrderModel order,
        AgentConfig config,
        bool isTestPrint = false,
        CancellationToken ct = default)
    {
        if (config.PrinterType.Equals("network", StringComparison.OrdinalIgnoreCase))
        {
            await NetworkEscPosDriver.PrintAsync(order, config, ct);
            return;
        }

        if (config.PrintMode.Equals("label", StringComparison.OrdinalIgnoreCase))
        {
            await LabelPrinterDriver.PrintLabelAsync(order, config, isTestPrint);
            return;
        }

        await WindowsPrinterDriver.PrintReceiptAsync(order, config);
    }
}
