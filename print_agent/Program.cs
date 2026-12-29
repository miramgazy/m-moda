using MmodaPrintAgent.UI;

namespace MmodaPrintAgent;

internal static class Program
{
    private const string MutexName = @"Global\MmodaPrintAgent_SingleInstance_v2";

    [STAThread]
    private static void Main(string[] args)
    {
        using var mutex = new Mutex(initiallyOwned: true, MutexName, out bool createdNew);
        if (!createdNew)
        {
            MessageBox.Show(
                "Агент печати MEDINA MODA уже запущен.\nПроверьте иконку в системном трее (возле часов).",
                "MMODA Print Agent",
                MessageBoxButtons.OK,
                MessageBoxIcon.Information
            );
            return;
        }

        ApplicationConfiguration.Initialize();

        bool startMinimized = args.Any(a =>
            a.Equals("--minimized", StringComparison.OrdinalIgnoreCase)
            || a.Equals("-m", StringComparison.OrdinalIgnoreCase)
        );

        Application.Run(new MainForm(startMinimized));
    }
}
