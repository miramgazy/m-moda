using System.Drawing;
using System.Runtime.InteropServices;
using MmodaPrintAgent.Models;
using MmodaPrintAgent.Services;

namespace MmodaPrintAgent.UI;

public sealed class MainForm : Form
{
    [DllImport("user32.dll", SetLastError = true)]
    private static extern bool DestroyIcon(IntPtr hIcon);

    private readonly DatabaseService _dbService = new();
    private readonly PrintWorker _worker;
    private AgentConfig _config;
    private readonly bool _launchMinimized;

    private bool _isExplicitExit;
    private bool _trayHintShown;
    private Icon? _currentTrayIcon;

    // Tray controls
    private NotifyIcon _trayIcon = null!;
    private ToolStripMenuItem _trayStatusItem = null!;
    private ToolStripMenuItem _trayAutoPrintItem = null!;

    // Header banner
    private Panel _statusBanner = null!;
    private Label _lblStatus = null!;
    private CheckBox _chkQuickAutoPrint = null!;

    // Tab 1: Database
    private TextBox _txtAgentName = null!;
    private TextBox _txtDbHost = null!;
    private NumericUpDown _numDbPort = null!;
    private TextBox _txtDbName = null!;
    private TextBox _txtDbUser = null!;
    private TextBox _txtDbPassword = null!;
    private CheckBox _chkShowPassword = null!;
    private ComboBox _cmbSslMode = null!;
    private Button _btnTestDb = null!;
    private Button _btnSaveDb = null!;
    private Label _lblDbTestResult = null!;

    // Tab 2: Printer & Format
    private RadioButton _rbModeReceipt = null!;
    private RadioButton _rbModeLabel = null!;
    private GroupBox _grpReceiptSettings = null!;
    private ComboBox _cmbReceiptWidth = null!;
    private CheckBox _chkCutPaper = null!;

    private GroupBox _grpLabelSettings = null!;
    private ComboBox _cmbLabelPreset = null!;
    private NumericUpDown _numLabelWidthMm = null!;
    private NumericUpDown _numLabelHeightMm = null!;
    private NumericUpDown _numLabelMarginMm = null!;
    private NumericUpDown _numLabelGapMm = null!;
    private CheckBox _chkLabelLandscape = null!;

    private RadioButton _rbConnWindows = null!;
    private RadioButton _rbConnNetwork = null!;
    private ComboBox _cmbWindowsPrinters = null!;
    private Button _btnRefreshPrinters = null!;
    private TextBox _txtNetworkIp = null!;
    private NumericUpDown _numNetworkPort = null!;

    private CheckBox _chkQrCode = null!;
    private CheckBox _chkAutoPrint = null!;
    private NumericUpDown _numPollSeconds = null!;
    private CheckBox _chkStartWithWindows = null!;
    private CheckBox _chkStartMinimized = null!;
    private Button _btnSavePrinter = null!;
    private Button _btnTestPrint = null!;

    // Tab 3: Orders & Logs
    private DataGridView _gridOrders = null!;
    private Button _btnRefreshOrders = null!;
    private Button _btnReprintSelected = null!;
    private TextBox _txtLogs = null!;
    private Button _btnClearLogs = null!;

    private bool _suppressPresetEvent;
    private bool _suppressQuickAutoEvent;

    public MainForm(bool launchMinimized = false)
    {
        _launchMinimized = launchMinimized;
        _config = ConfigStore.Load();
        _worker = new PrintWorker(_dbService, _config);

        InitializeComponent();
        InitializeTray();
        LoadConfigToControls();

        _worker.LogReceived += msg => RunOnUi(() => AppendLog(msg));
        _worker.StateChanged += (state, detail) => RunOnUi(() => ApplyRuntimeState(state, detail));
        _worker.OrderPrinted += printedOrder => RunOnUi(() => { _ = RefreshOrdersAsync(); });

        _worker.Start();

        if (_launchMinimized || _config.StartMinimizedToTray)
        {
            WindowState = FormWindowState.Minimized;
            ShowInTaskbar = false;
        }
    }

    protected override void OnShown(EventArgs e)
    {
        base.OnShown(e);
        if (_launchMinimized || _config.StartMinimizedToTray)
        {
            Hide();
            ShowInTaskbar = true;
        }
        else if (_config.HasDbSettings)
        {
            _ = RefreshOrdersAsync();
        }
    }

    private void InitializeComponent()
    {
        Text = "MEDINA MODA — Агент печати заказов";
        Size = new Size(780, 650);
        MinimumSize = new Size(720, 600);
        StartPosition = FormStartPosition.CenterScreen;
        Font = new Font("Segoe UI", 9.5f);
        BackColor = Color.FromArgb(248, 247, 244);

        // Top status banner
        _statusBanner = new Panel
        {
            Dock = DockStyle.Top,
            Height = 56,
            Padding = new Padding(14, 10, 14, 10),
            BackColor = Color.FromArgb(235, 232, 226),
        };

        _lblStatus = new Label
        {
            Text = "● Инициализация...",
            AutoSize = false,
            Dock = DockStyle.Fill,
            TextAlign = ContentAlignment.MiddleLeft,
            Font = new Font("Segoe UI", 10f, FontStyle.Bold),
            ForeColor = Color.FromArgb(45, 42, 38),
        };

        var rightHeaderPanel = new FlowLayoutPanel
        {
            Dock = DockStyle.Right,
            AutoSize = true,
            FlowDirection = FlowDirection.LeftToRight,
            WrapContents = false,
            Padding = new Padding(0, 4, 0, 0),
        };

        _chkQuickAutoPrint = new CheckBox
        {
            Text = "Автопечать",
            AutoSize = true,
            Font = new Font("Segoe UI", 9.5f, FontStyle.Bold),
            Margin = new Padding(0, 5, 12, 0),
        };
        _chkQuickAutoPrint.CheckedChanged += (_, _) =>
        {
            if (_suppressQuickAutoEvent) return;
            _chkAutoPrint.Checked = _chkQuickAutoPrint.Checked;
            SaveAllSettingsAndApply(showDialog: false);
        };

        var btnMinimizeToTray = new Button
        {
            Text = "Свернуть в трей",
            AutoSize = true,
            Height = 30,
            FlatStyle = FlatStyle.System,
        };
        btnMinimizeToTray.Click += (_, _) => MinimizeToTray();

        rightHeaderPanel.Controls.Add(_chkQuickAutoPrint);
        rightHeaderPanel.Controls.Add(btnMinimizeToTray);
        _statusBanner.Controls.Add(_lblStatus);
        _statusBanner.Controls.Add(rightHeaderPanel);

        // TabControl
        var tabs = new TabControl
        {
            Dock = DockStyle.Fill,
            Padding = new Point(12, 6),
        };

        tabs.TabPages.Add(BuildDatabaseTab());
        tabs.TabPages.Add(BuildPrinterTab());
        tabs.TabPages.Add(BuildOrdersAndLogsTab());

        Controls.Add(tabs);
        Controls.Add(_statusBanner);
    }

    private TabPage BuildDatabaseTab()
    {
        var page = new TabPage("База данных (PostgreSQL)")
        {
            Padding = new Padding(16),
            BackColor = Color.White,
        };

        var layout = new TableLayoutPanel
        {
            Dock = DockStyle.Top,
            AutoSize = true,
            ColumnCount = 2,
            Padding = new Padding(4),
        };
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 180));
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));

        _txtAgentName = new TextBox { Width = 340 };
        _txtDbHost = new TextBox { Width = 340, PlaceholderText = "например: 123.45.67.89 или localhost" };
        _numDbPort = new NumericUpDown { Minimum = 1, Maximum = 65535, Value = 5432, Width = 120 };
        _txtDbName = new TextBox { Width = 340, PlaceholderText = "mmoda" };
        _txtDbUser = new TextBox { Width = 340, PlaceholderText = "mmoda" };

        var passFlow = new FlowLayoutPanel { AutoSize = true, FlowDirection = FlowDirection.LeftToRight, Margin = new Padding(0) };
        _txtDbPassword = new TextBox { Width = 260, UseSystemPasswordChar = true };
        _chkShowPassword = new CheckBox { Text = "Показать", AutoSize = true, Margin = new Padding(8, 4, 0, 0) };
        _chkShowPassword.CheckedChanged += (_, _) => _txtDbPassword.UseSystemPasswordChar = !_chkShowPassword.Checked;
        passFlow.Controls.Add(_txtDbPassword);
        passFlow.Controls.Add(_chkShowPassword);

        _cmbSslMode = new ComboBox
        {
            DropDownStyle = ComboBoxStyle.DropDownList,
            Width = 180,
        };
        _cmbSslMode.Items.AddRange(new object[] { "Prefer", "Require", "Disable" });

        AddRow(layout, 0, "Имя агента (в админке):", _txtAgentName);
        AddRow(layout, 1, "Host (IP / домен):", _txtDbHost);
        AddRow(layout, 2, "Port:", _numDbPort);
        AddRow(layout, 3, "Database:", _txtDbName);
        AddRow(layout, 4, "Username:", _txtDbUser);
        AddRow(layout, 5, "Password:", passFlow);
        AddRow(layout, 6, "SSL Mode:", _cmbSslMode);

        var btnFlow = new FlowLayoutPanel
        {
            AutoSize = true,
            FlowDirection = FlowDirection.LeftToRight,
            Margin = new Padding(0, 12, 0, 6),
        };
        _btnTestDb = new Button { Text = "Проверить подключение", AutoSize = true, Height = 34, Padding = new Padding(10, 0, 10, 0) };
        _btnSaveDb = new Button { Text = "Сохранить и подключиться", AutoSize = true, Height = 34, Padding = new Padding(10, 0, 10, 0) };
        _btnTestDb.Click += async (_, _) => await TestDatabaseConnectionAsync();
        _btnSaveDb.Click += (_, _) => SaveAllSettingsAndApply(showDialog: true);
        btnFlow.Controls.Add(_btnTestDb);
        btnFlow.Controls.Add(_btnSaveDb);

        AddRow(layout, 7, "", btnFlow);

        _lblDbTestResult = new Label
        {
            AutoSize = false,
            Width = 480,
            Height = 52,
            ForeColor = Color.DimGray,
            Margin = new Padding(0, 6, 0, 0),
        };
        AddRow(layout, 8, "Результат:", _lblDbTestResult);

        var hint = new Label
        {
            Dock = DockStyle.Bottom,
            Height = 46,
            ForeColor = Color.FromArgb(100, 100, 100),
            Text = "Пароль БД шифруется локально средствами Windows (DPAPI) и хранится в %APPDATA%\\MmodaPrintAgent\\config.json.\nАгент отправляет сигнал «Онлайн» в таблицу print_agents каждые 15 секунд.",
        };

        page.Controls.Add(layout);
        page.Controls.Add(hint);
        return page;
    }

    private TabPage BuildPrinterTab()
    {
        var page = new TabPage("Принтер и формат")
        {
            Padding = new Padding(14),
            BackColor = Color.White,
            AutoScroll = true,
        };

        var mainStack = new FlowLayoutPanel
        {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.TopDown,
            WrapContents = false,
            AutoScroll = true,
        };

        // 1. Print Mode (Receipt default vs Label printer)
        var grpMode = new GroupBox
        {
            Text = "1. Тип носителя (по умолчанию — чековый принтер)",
            Width = 690,
            Height = 62,
            Padding = new Padding(12, 8, 12, 8),
        };
        _rbModeReceipt = new RadioButton { Text = "Чековый принтер (термолента 58/80 мм)", AutoSize = true, Location = new Point(16, 26), Checked = true };
        _rbModeLabel = new RadioButton { Text = "Принтер этикеток (термоэтикетки с размером в мм)", AutoSize = true, Location = new Point(320, 26) };
        _rbModeReceipt.CheckedChanged += (_, _) => UpdatePrinterModeVisibility();
        _rbModeLabel.CheckedChanged += (_, _) => UpdatePrinterModeVisibility();
        grpMode.Controls.Add(_rbModeReceipt);
        grpMode.Controls.Add(_rbModeLabel);
        mainStack.Controls.Add(grpMode);

        // 2a. Receipt Settings
        _grpReceiptSettings = new GroupBox
        {
            Text = "Настройки чекового принтера",
            Width = 690,
            Height = 68,
            Padding = new Padding(12, 8, 12, 8),
        };
        var lblW = new Label { Text = "Ширина строки:", AutoSize = true, Location = new Point(16, 30) };
        _cmbReceiptWidth = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 140, Location = new Point(130, 26) };
        _cmbReceiptWidth.Items.AddRange(new object[] { "32 символа (58 мм)", "42 символа (72 мм)", "48 символов (80 мм)" });
        _chkCutPaper = new CheckBox { Text = "Автоотрезка ESC/POS (только для сетевого принтера)", AutoSize = true, Location = new Point(290, 28) };
        _grpReceiptSettings.Controls.AddRange(new Control[] { lblW, _cmbReceiptWidth, _chkCutPaper });
        mainStack.Controls.Add(_grpReceiptSettings);

        // 2b. Label Settings (shown only when Label printer selected)
        _grpLabelSettings = new GroupBox
        {
            Text = "Настройки принтера этикеток (укажите размер этикетки)",
            Width = 690,
            Height = 112,
            Padding = new Padding(12, 8, 12, 8),
            Visible = false,
        };
        var lblPreset = new Label { Text = "Размер (пресет):", AutoSize = true, Location = new Point(16, 30) };
        _cmbLabelPreset = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 190, Location = new Point(135, 26) };
        _cmbLabelPreset.Items.AddRange(new object[]
        {
            "58 × 40 мм",
            "58 × 60 мм",
            "75 × 120 мм",
            "100 × 150 мм (A6)",
            "Свой размер (мм)",
        });
        _cmbLabelPreset.SelectedIndexChanged += (_, _) => ApplyLabelPreset();

        _chkLabelLandscape = new CheckBox { Text = "Альбомная ориентация", AutoSize = true, Location = new Point(350, 28) };

        var lblWidthMm = new Label { Text = "Ширина (мм):", AutoSize = true, Location = new Point(16, 68) };
        _numLabelWidthMm = new NumericUpDown { Minimum = 20, Maximum = 210, Value = 75, Width = 68, Location = new Point(112, 65) };
        var lblHeightMm = new Label { Text = "Высота (мм):", AutoSize = true, Location = new Point(195, 68) };
        _numLabelHeightMm = new NumericUpDown { Minimum = 20, Maximum = 300, Value = 120, Width = 68, Location = new Point(286, 65) };
        var lblMarginMm = new Label { Text = "Отступ (мм):", AutoSize = true, Location = new Point(370, 68) };
        _numLabelMarginMm = new NumericUpDown { Minimum = 0, Maximum = 15, Value = 2, Width = 54, Location = new Point(458, 65) };
        var lblGapMm = new Label { Text = "Зазор GAP (мм):", AutoSize = true, Location = new Point(524, 68) };
        _numLabelGapMm = new NumericUpDown { Minimum = 0, Maximum = 15, Value = 2, Width = 54, Location = new Point(625, 65) };

        _numLabelWidthMm.ValueChanged += (_, _) => SyncPresetFromNumeric();
        _numLabelHeightMm.ValueChanged += (_, _) => SyncPresetFromNumeric();

        _grpLabelSettings.Controls.AddRange(new Control[]
        {
            lblPreset, _cmbLabelPreset, _chkLabelLandscape,
            lblWidthMm, _numLabelWidthMm, lblHeightMm, _numLabelHeightMm,
            lblMarginMm, _numLabelMarginMm, lblGapMm, _numLabelGapMm,
        });
        mainStack.Controls.Add(_grpLabelSettings);

        // 3. Printer Connection (Windows USB vs Network IP:9100)
        var grpConn = new GroupBox
        {
            Text = "2. Подключение принтера",
            Width = 690,
            Height = 112,
            Padding = new Padding(12, 8, 12, 8),
        };
        _rbConnWindows = new RadioButton { Text = "Windows-принтер (USB / системный драйвер):", AutoSize = true, Location = new Point(16, 28), Checked = true };
        _cmbWindowsPrinters = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 280, Location = new Point(310, 25) };
        _btnRefreshPrinters = new Button { Text = "Обновить", Width = 80, Height = 26, Location = new Point(598, 24) };
        _btnRefreshPrinters.Click += (_, _) => PopulateWindowsPrinters(_cmbWindowsPrinters.SelectedItem?.ToString());

        _rbConnNetwork = new RadioButton { Text = "Сетевой принтер (TCP IP:Port):", AutoSize = true, Location = new Point(16, 68) };
        var lblIp = new Label { Text = "IP:", AutoSize = true, Location = new Point(250, 70) };
        _txtNetworkIp = new TextBox { Width = 160, Location = new Point(275, 67) };
        var lblPort = new Label { Text = "Порт:", AutoSize = true, Location = new Point(450, 70) };
        _numNetworkPort = new NumericUpDown { Minimum = 1, Maximum = 65535, Value = 9100, Width = 80, Location = new Point(495, 67) };

        _rbConnWindows.CheckedChanged += (_, _) => UpdateConnectionInputsEnabled();
        _rbConnNetwork.CheckedChanged += (_, _) => UpdateConnectionInputsEnabled();

        grpConn.Controls.AddRange(new Control[]
        {
            _rbConnWindows, _cmbWindowsPrinters, _btnRefreshPrinters,
            _rbConnNetwork, lblIp, _txtNetworkIp, lblPort, _numNetworkPort,
        });
        mainStack.Controls.Add(grpConn);

        // 4. Common options
        var grpCommon = new GroupBox
        {
            Text = "3. Общие параметры агента",
            Width = 690,
            Height = 104,
            Padding = new Padding(12, 8, 12, 8),
        };
        _chkQrCode = new CheckBox { Text = "Печатать QR-код (номер заказа)", AutoSize = true, Location = new Point(16, 26) };
        _chkAutoPrint = new CheckBox { Text = "Автоматическая печать новых заказов", AutoSize = true, Location = new Point(16, 54) };
        var lblPoll = new Label { Text = "Опрос БД (сек):", AutoSize = true, Location = new Point(310, 56) };
        _numPollSeconds = new NumericUpDown { Minimum = 2, Maximum = 60, Value = 5, Width = 58, Location = new Point(420, 53) };

        _chkStartWithWindows = new CheckBox { Text = "Запускать вместе с Windows", AutoSize = true, Location = new Point(310, 26) };
        _chkStartMinimized = new CheckBox { Text = "Сразу сворачивать в трей", AutoSize = true, Location = new Point(510, 26) };

        grpCommon.Controls.AddRange(new Control[]
        {
            _chkQrCode, _chkAutoPrint, lblPoll, _numPollSeconds,
            _chkStartWithWindows, _chkStartMinimized,
        });
        mainStack.Controls.Add(grpCommon);

        // Action buttons
        var actions = new FlowLayoutPanel
        {
            Width = 690,
            Height = 46,
            FlowDirection = FlowDirection.LeftToRight,
            Padding = new Padding(0, 8, 0, 0),
        };
        _btnSavePrinter = new Button { Text = "Сохранить настройки", AutoSize = true, Height = 34, Padding = new Padding(12, 0, 12, 0) };
        _btnTestPrint = new Button { Text = "Тестовая печать", AutoSize = true, Height = 34, Padding = new Padding(12, 0, 12, 0) };
        _btnSavePrinter.Click += (_, _) => SaveAllSettingsAndApply(showDialog: true);
        _btnTestPrint.Click += async (_, _) => await RunTestPrintAsync();
        actions.Controls.Add(_btnSavePrinter);
        actions.Controls.Add(_btnTestPrint);
        mainStack.Controls.Add(actions);

        page.Controls.Add(mainStack);
        return page;
    }

    private TabPage BuildOrdersAndLogsTab()
    {
        var page = new TabPage("Заказы и журнал")
        {
            Padding = new Padding(12),
            BackColor = Color.White,
        };

        var split = new SplitContainer
        {
            Dock = DockStyle.Fill,
            Orientation = Orientation.Horizontal,
            SplitterDistance = 240,
        };

        // Top: Recent orders
        var topPanel = new Panel { Dock = DockStyle.Fill };
        var orderToolbar = new FlowLayoutPanel
        {
            Dock = DockStyle.Top,
            Height = 38,
            FlowDirection = FlowDirection.LeftToRight,
        };
        _btnRefreshOrders = new Button { Text = "Обновить заказы", AutoSize = true, Height = 30 };
        _btnReprintSelected = new Button { Text = "Распечатать выбранный", AutoSize = true, Height = 30 };
        _btnRefreshOrders.Click += async (_, _) => await RefreshOrdersAsync();
        _btnReprintSelected.Click += async (_, _) => await PrintSelectedOrderAsync();
        orderToolbar.Controls.Add(_btnRefreshOrders);
        orderToolbar.Controls.Add(_btnReprintSelected);

        _gridOrders = new DataGridView
        {
            Dock = DockStyle.Fill,
            ReadOnly = true,
            AllowUserToAddRows = false,
            AllowUserToDeleteRows = false,
            SelectionMode = DataGridViewSelectionMode.FullRowSelect,
            MultiSelect = false,
            AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill,
            RowHeadersVisible = false,
            BackgroundColor = Color.White,
        };
        _gridOrders.Columns.Add("OrderNumber", "Номер заказа");
        _gridOrders.Columns.Add("CreatedAt", "Дата");
        _gridOrders.Columns.Add("Customer", "Клиент");
        _gridOrders.Columns.Add("Total", "Сумма");
        _gridOrders.Columns.Add("PrintStatus", "Печать");

        topPanel.Controls.Add(_gridOrders);
        topPanel.Controls.Add(orderToolbar);
        split.Panel1.Controls.Add(topPanel);

        // Bottom: Live logs
        var bottomPanel = new Panel { Dock = DockStyle.Fill };
        var logHeader = new FlowLayoutPanel
        {
            Dock = DockStyle.Top,
            Height = 34,
            FlowDirection = FlowDirection.LeftToRight,
        };
        var lblLog = new Label { Text = "Журнал работы агента:", AutoSize = true, Padding = new Padding(0, 7, 12, 0), Font = new Font("Segoe UI", 9f, FontStyle.Bold) };
        _btnClearLogs = new Button { Text = "Очистить", AutoSize = true, Height = 26 };
        _btnClearLogs.Click += (_, _) => _txtLogs.Clear();
        logHeader.Controls.Add(lblLog);
        logHeader.Controls.Add(_btnClearLogs);

        _txtLogs = new TextBox
        {
            Dock = DockStyle.Fill,
            Multiline = true,
            ReadOnly = true,
            ScrollBars = ScrollBars.Vertical,
            Font = new Font("Consolas", 9f),
            BackColor = Color.FromArgb(24, 24, 27),
            ForeColor = Color.FromArgb(228, 228, 231),
        };

        bottomPanel.Controls.Add(_txtLogs);
        bottomPanel.Controls.Add(logHeader);
        split.Panel2.Controls.Add(bottomPanel);

        page.Controls.Add(split);
        return page;
    }

    private void InitializeTray()
    {
        var trayMenu = new ContextMenuStrip();
        _trayStatusItem = new ToolStripMenuItem("● Инициализация...") { Enabled = false };
        var openItem = new ToolStripMenuItem("Открыть окно", null, (_, _) => RestoreFromTray());
        _trayAutoPrintItem = new ToolStripMenuItem("Автопечать: Выкл", null, (_, _) =>
        {
            _chkAutoPrint.Checked = !_chkAutoPrint.Checked;
            SaveAllSettingsAndApply(showDialog: false);
        });
        var testPrintItem = new ToolStripMenuItem("Тестовая печать", null, async (_, _) => await RunTestPrintAsync());
        var exitItem = new ToolStripMenuItem("Выход (остановить агент)", null, async (_, _) => await ExitApplicationAsync());

        trayMenu.Items.Add(_trayStatusItem);
        trayMenu.Items.Add(new ToolStripSeparator());
        trayMenu.Items.Add(openItem);
        trayMenu.Items.Add(_trayAutoPrintItem);
        trayMenu.Items.Add(testPrintItem);
        trayMenu.Items.Add(new ToolStripSeparator());
        trayMenu.Items.Add(exitItem);

        _currentTrayIcon = CreateStatusIcon(Color.Gray);
        _trayIcon = new NotifyIcon
        {
            Icon = _currentTrayIcon,
            Text = "MMODA Print Agent",
            ContextMenuStrip = trayMenu,
            Visible = true,
        };
        _trayIcon.DoubleClick += (_, _) => RestoreFromTray();
    }

    private void LoadConfigToControls()
    {
        _txtAgentName.Text = _config.AgentName;
        _txtDbHost.Text = _config.DbHost;
        _numDbPort.Value = Math.Clamp(_config.DbPort, 1, 65535);
        _txtDbName.Text = _config.DbName;
        _txtDbUser.Text = _config.DbUser;
        _txtDbPassword.Text = _config.DbPassword;
        _cmbSslMode.SelectedItem = _cmbSslMode.Items.Contains(_config.DbSslMode) ? _config.DbSslMode : "Prefer";

        _rbModeLabel.Checked = _config.PrintMode.Equals("label", StringComparison.OrdinalIgnoreCase);
        _rbModeReceipt.Checked = !_rbModeLabel.Checked;

        _cmbReceiptWidth.SelectedIndex = _config.ReceiptCharsPerLine switch
        {
            <= 34 => 0,
            <= 44 => 1,
            _ => 2,
        };
        _chkCutPaper.Checked = _config.CutPaper;

        _numLabelWidthMm.Value = Math.Clamp(_config.LabelWidthMm, 20, 210);
        _numLabelHeightMm.Value = Math.Clamp(_config.LabelHeightMm, 20, 300);
        _numLabelMarginMm.Value = Math.Clamp(_config.LabelMarginMm, 0, 15);
        _numLabelGapMm.Value = Math.Clamp(_config.LabelGapMm, 0, 15);
        _chkLabelLandscape.Checked = _config.LabelLandscape;
        SyncPresetFromNumeric();

        _rbConnNetwork.Checked = _config.PrinterType.Equals("network", StringComparison.OrdinalIgnoreCase);
        _rbConnWindows.Checked = !_rbConnNetwork.Checked;
        PopulateWindowsPrinters(_config.WindowsPrinterName);
        _txtNetworkIp.Text = _config.NetworkPrinterIp;
        _numNetworkPort.Value = Math.Clamp(_config.NetworkPrinterPort, 1, 65535);

        _chkQrCode.Checked = _config.PrintQrCode;
        _chkAutoPrint.Checked = _config.AutoPrintEnabled;
        _numPollSeconds.Value = Math.Clamp(_config.PollIntervalSeconds, 2, 60);
        _chkStartWithWindows.Checked = _config.StartWithWindows || AutoStartService.IsEnabled();
        _chkStartMinimized.Checked = _config.StartMinimizedToTray;

        SyncQuickAutoPrintCheckbox(_config.AutoPrintEnabled);
        UpdatePrinterModeVisibility();
        UpdateConnectionInputsEnabled();
    }

    private AgentConfig ReadConfigFromControls()
    {
        int receiptChars = _cmbReceiptWidth.SelectedIndex switch
        {
            1 => 42,
            2 => 48,
            _ => 32,
        };

        return new AgentConfig
        {
            AgentId = _config.AgentId,
            AgentName = string.IsNullOrWhiteSpace(_txtAgentName.Text) ? $"Касса ({Environment.MachineName})" : _txtAgentName.Text.Trim(),
            DbHost = DatabaseService.SanitizeHost(_txtDbHost.Text),
            DbPort = (int)_numDbPort.Value,
            DbName = _txtDbName.Text.Trim(),
            DbUser = _txtDbUser.Text.Trim(),
            DbPassword = _txtDbPassword.Text,
            DbSslMode = _cmbSslMode.SelectedItem?.ToString() ?? "Prefer",
            PrintMode = _rbModeLabel.Checked ? "label" : "receipt",
            ReceiptCharsPerLine = receiptChars,
            CutPaper = _chkCutPaper.Checked,
            LabelWidthMm = (int)_numLabelWidthMm.Value,
            LabelHeightMm = (int)_numLabelHeightMm.Value,
            LabelMarginMm = (int)_numLabelMarginMm.Value,
            LabelGapMm = (int)_numLabelGapMm.Value,
            LabelLandscape = _chkLabelLandscape.Checked,
            PrinterType = _rbConnNetwork.Checked ? "network" : "windows",
            WindowsPrinterName = _cmbWindowsPrinters.SelectedItem?.ToString() ?? string.Empty,
            NetworkPrinterIp = _txtNetworkIp.Text.Trim(),
            NetworkPrinterPort = (int)_numNetworkPort.Value,
            PrintQrCode = _chkQrCode.Checked,
            AutoPrintEnabled = _chkAutoPrint.Checked,
            PollIntervalSeconds = (int)_numPollSeconds.Value,
            HeartbeatIntervalSeconds = _config.HeartbeatIntervalSeconds,
            StartWithWindows = _chkStartWithWindows.Checked,
            StartMinimizedToTray = _chkStartMinimized.Checked,
        };
    }

    private void SaveAllSettingsAndApply(bool showDialog)
    {
        _config = ReadConfigFromControls();
        ConfigStore.Save(_config);
        try
        {
            AutoStartService.SetEnabled(_config.StartWithWindows);
        }
        catch (Exception ex)
        {
            AppendLog($"Не удалось обновить автозапуск Windows: {ex.Message}");
        }

        SyncQuickAutoPrintCheckbox(_config.AutoPrintEnabled);
        _trayAutoPrintItem.Text = _config.AutoPrintEnabled ? "Автопечать: Вкл (нажмите для паузы)" : "Автопечать: Выкл (нажмите для запуска)";
        _worker.UpdateConfig(_config);
        AppendLog($"Настройки сохранены (режим: {(_config.PrintMode == "label" ? $"Этикетка {_config.FormattedLabelSize}" : "Чековый")}, принтер: {_config.EffectivePrinterName}).");

        if (showDialog)
        {
            MessageBox.Show(this, "Настройки успешно сохранены и применены.", "MMODA Print Agent", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }
    }

    private async Task TestDatabaseConnectionAsync()
    {
        _btnTestDb.Enabled = false;
        _lblDbTestResult.ForeColor = Color.DimGray;
        _lblDbTestResult.Text = "Проверка подключения...";
        try
        {
            var draft = ReadConfigFromControls();
            var (ok, msg) = await _dbService.TestConnectionAsync(draft);
            _lblDbTestResult.ForeColor = ok ? Color.ForestGreen : Color.Firebrick;
            _lblDbTestResult.Text = msg;
            AppendLog(msg);
        }
        finally
        {
            _btnTestDb.Enabled = true;
        }
    }

    private async Task RunTestPrintAsync()
    {
        _btnTestPrint.Enabled = false;
        try
        {
            var draft = ReadConfigFromControls();
            var sample = OrderModel.CreateSampleOrder();
            AppendLog($"Запуск тестовой печати ({(draft.PrintMode == "label" ? $"этикетка {draft.FormattedLabelSize}" : "чек")})...");
            await PrinterDispatcher.PrintOrderAsync(sample, draft, isTestPrint: true);
            AppendLog("Тестовая печать отправлена на принтер.");
        }
        catch (Exception ex)
        {
            AppendLog($"Ошибка тестовой печати: {ex.Message}");
            MessageBox.Show(this, $"Ошибка тестовой печати:\n{ex.Message}", "Ошибка печати", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
        finally
        {
            _btnTestPrint.Enabled = true;
        }
    }

    private async Task RefreshOrdersAsync()
    {
        if (!_config.HasDbSettings)
        {
            return;
        }

        _btnRefreshOrders.Enabled = false;
        try
        {
            var orders = await _dbService.FetchRecentOrdersAsync(_config, limit: 25);
            _gridOrders.Rows.Clear();
            foreach (var o in orders)
            {
                string printStatus = !string.IsNullOrEmpty(o.PrintError)
                    ? "Ошибка"
                    : o.ReprintRequested
                        ? "Перепечать…"
                        : o.IsPrinted
                            ? "Распечатан"
                            : "Ожидает";

                int rowIdx = _gridOrders.Rows.Add(
                    o.OrderNumber,
                    o.CreatedAt.ToLocalTime().ToString("dd.MM HH:mm"),
                    o.CustomerName,
                    ReceiptFormatter.FormatMoney(o.TotalAmount),
                    printStatus
                );
                _gridOrders.Rows[rowIdx].Tag = o.Id;
            }
        }
        catch (Exception ex)
        {
            AppendLog($"Не удалось загрузить заказы: {ex.Message}");
        }
        finally
        {
            _btnRefreshOrders.Enabled = true;
        }
    }

    private async Task PrintSelectedOrderAsync()
    {
        if (_gridOrders.SelectedRows.Count == 0 || _gridOrders.SelectedRows[0].Tag is not Guid orderId)
        {
            MessageBox.Show(this, "Выберите заказ в таблице.", "MMODA Print Agent", MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }

        _btnReprintSelected.Enabled = false;
        try
        {
            await _worker.PrintSingleOrderManuallyAsync(orderId);
            await RefreshOrdersAsync();
        }
        catch (Exception ex)
        {
            AppendLog($"Ошибка ручной печати: {ex.Message}");
            MessageBox.Show(this, $"Не удалось распечатать заказ:\n{ex.Message}", "Ошибка печати", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
        finally
        {
            _btnReprintSelected.Enabled = true;
        }
    }

    private void PopulateWindowsPrinters(string? preferred)
    {
        _cmbWindowsPrinters.Items.Clear();
        var printers = WindowsPrinterDriver.GetInstalledPrinters();
        foreach (string p in printers)
        {
            _cmbWindowsPrinters.Items.Add(p);
        }

        if (!string.IsNullOrWhiteSpace(preferred) && _cmbWindowsPrinters.Items.Contains(preferred))
        {
            _cmbWindowsPrinters.SelectedItem = preferred;
        }
        else if (_cmbWindowsPrinters.Items.Count > 0)
        {
            _cmbWindowsPrinters.SelectedIndex = 0;
        }
    }

    private void UpdatePrinterModeVisibility()
    {
        bool isLabel = _rbModeLabel.Checked;
        _grpReceiptSettings.Visible = !isLabel;
        _grpLabelSettings.Visible = isLabel;
    }

    private void UpdateConnectionInputsEnabled()
    {
        bool isWindows = _rbConnWindows.Checked;
        _cmbWindowsPrinters.Enabled = isWindows;
        _btnRefreshPrinters.Enabled = isWindows;
        _txtNetworkIp.Enabled = !isWindows;
        _numNetworkPort.Enabled = !isWindows;
        _chkCutPaper.Enabled = !isWindows;
    }

    private void ApplyLabelPreset()
    {
        if (_suppressPresetEvent) return;
        _suppressPresetEvent = true;
        try
        {
            switch (_cmbLabelPreset.SelectedIndex)
            {
                case 0:
                    _numLabelWidthMm.Value = 58;
                    _numLabelHeightMm.Value = 40;
                    break;
                case 1:
                    _numLabelWidthMm.Value = 58;
                    _numLabelHeightMm.Value = 60;
                    break;
                case 2:
                    _numLabelWidthMm.Value = 75;
                    _numLabelHeightMm.Value = 120;
                    break;
                case 3:
                    _numLabelWidthMm.Value = 100;
                    _numLabelHeightMm.Value = 150;
                    break;
            }
        }
        finally
        {
            _suppressPresetEvent = false;
        }
    }

    private void SyncPresetFromNumeric()
    {
        if (_suppressPresetEvent) return;
        _suppressPresetEvent = true;
        try
        {
            int w = (int)_numLabelWidthMm.Value;
            int h = (int)_numLabelHeightMm.Value;
            _cmbLabelPreset.SelectedIndex = (w, h) switch
            {
                (58, 40) => 0,
                (58, 60) => 1,
                (75, 120) => 2,
                (100, 150) => 3,
                _ => 4,
            };
        }
        finally
        {
            _suppressPresetEvent = false;
        }
    }

    private void SyncQuickAutoPrintCheckbox(bool enabled)
    {
        _suppressQuickAutoEvent = true;
        _chkQuickAutoPrint.Checked = enabled;
        _suppressQuickAutoEvent = false;
    }

    private void ApplyRuntimeState(AgentRuntimeState state, string detail)
    {
        Color dotColor;
        Color bannerBg;
        Color textFg;

        switch (state)
        {
            case AgentRuntimeState.OnlineReady:
                dotColor = Color.FromArgb(22, 163, 74);
                bannerBg = Color.FromArgb(220, 252, 231);
                textFg = Color.FromArgb(22, 101, 52);
                break;
            case AgentRuntimeState.OnlinePaused:
                dotColor = Color.FromArgb(217, 119, 6);
                bannerBg = Color.FromArgb(254, 243, 199);
                textFg = Color.FromArgb(146, 64, 14);
                break;
            case AgentRuntimeState.Error:
                dotColor = Color.FromArgb(220, 38, 38);
                bannerBg = Color.FromArgb(254, 226, 226);
                textFg = Color.FromArgb(153, 27, 27);
                break;
            default:
                dotColor = Color.FromArgb(185, 28, 28);
                bannerBg = Color.FromArgb(245, 245, 244);
                textFg = Color.FromArgb(120, 113, 108);
                break;
        }

        _statusBanner.BackColor = bannerBg;
        _lblStatus.ForeColor = textFg;
        _lblStatus.Text = $"● {detail}";
        _trayStatusItem.Text = $"● {detail}";

        string shortTip = $"MMODA Print: {detail}";
        _trayIcon.Text = shortTip.Length > 63 ? shortTip[..63] : shortTip;

        var oldIcon = _currentTrayIcon;
        _currentTrayIcon = CreateStatusIcon(dotColor);
        _trayIcon.Icon = _currentTrayIcon;
        oldIcon?.Dispose();
    }

    private void AppendLog(string line)
    {
        if (_txtLogs.TextLength > 30000)
        {
            _txtLogs.Text = _txtLogs.Text[^15000..];
        }
        _txtLogs.AppendText(line + Environment.NewLine);
    }

    private void MinimizeToTray()
    {
        Hide();
        if (!_trayHintShown)
        {
            _trayHintShown = true;
            _trayIcon.ShowBalloonTip(
                2500,
                "MMODA Print Agent",
                "Агент свёрнут в системный трей и продолжает отслеживать новые заказы.",
                ToolTipIcon.Info
            );
        }
    }

    public void RestoreFromTray()
    {
        Show();
        WindowState = FormWindowState.Normal;
        ShowInTaskbar = true;
        Activate();
        BringToFront();
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (!_isExplicitExit && e.CloseReason == CloseReason.UserClosing)
        {
            e.Cancel = true;
            MinimizeToTray();
            return;
        }

        base.OnFormClosing(e);
    }

    private async Task ExitApplicationAsync()
    {
        _isExplicitExit = true;
        _trayIcon.Visible = false;
        await _worker.StopAndMarkOfflineAsync();
        _worker.Dispose();
        _currentTrayIcon?.Dispose();
        _trayIcon.Dispose();
        Application.Exit();
    }

    private void RunOnUi(Action action)
    {
        if (IsDisposed) return;
        if (InvokeRequired)
        {
            try
            {
                BeginInvoke(action);
            }
            catch
            {
                // Ignore race during shutdown
            }
        }
        else
        {
            action();
        }
    }

    private static void AddRow(TableLayoutPanel panel, int row, string labelText, Control control)
    {
        panel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        var lbl = new Label
        {
            Text = labelText,
            AutoSize = true,
            Anchor = AnchorStyles.Left,
            Margin = new Padding(0, 7, 8, 7),
        };
        control.Margin = new Padding(0, 4, 0, 4);
        panel.Controls.Add(lbl, 0, row);
        panel.Controls.Add(control, 1, row);
    }

    private static Icon CreateStatusIcon(Color color)
    {
        using var bmp = new Bitmap(16, 16);
        using (var g = Graphics.FromImage(bmp))
        {
            g.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
            g.Clear(Color.Transparent);
            using var bgBrush = new SolidBrush(Color.FromArgb(28, 25, 23));
            g.FillEllipse(bgBrush, 0, 0, 15, 15);
            using var dotBrush = new SolidBrush(color);
            g.FillEllipse(dotBrush, 3, 3, 9, 9);
        }

        IntPtr hIcon = bmp.GetHicon();
        try
        {
            using var tempIcon = Icon.FromHandle(hIcon);
            return (Icon)tempIcon.Clone();
        }
        finally
        {
            DestroyIcon(hIcon);
        }
    }
}
