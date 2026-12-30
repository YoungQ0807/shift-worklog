using System.ServiceProcess;
using System.Text;

namespace MicaCollector;

internal static class Ui
{
    public static FlowLayoutPanel Row(params object[] fields)
    {
        var row = new FlowLayoutPanel
        {
            AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink,
            Dock = DockStyle.Fill, WrapContents = false, Margin = new Padding(0, 2, 0, 2)
        };
        foreach (var field in fields)
            row.Controls.Add(field is Control control ? control :
                new Label { Text = field.ToString(), AutoSize = true, Margin = new Padding(6, 8, 3, 0) });
        return row;
    }

    public static Button Button(string text, Func<Task> action)
    {
        var button = new Button { AutoSize = true, Text = text, Padding = new Padding(5, 1, 5, 1) };
        button.Click += async (_, _) =>
        {
            button.Enabled = false;
            try { await action(); }
            catch (OperationCanceledException) { }
            catch (Exception e) { MessageBox.Show(e.Message, text + "失败", MessageBoxButtons.OK, MessageBoxIcon.Warning); }
            finally { button.Enabled = true; }
        };
        return button;
    }

    public static ComboBox Options(params string[] values)
    {
        var box = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList };
        box.Items.AddRange(values);
        box.SelectedIndex = 0;
        return box;
    }

    public static TableLayoutPanel Stack() => new()
    {
        Dock = DockStyle.Fill, ColumnCount = 1, AutoScroll = true, Padding = new Padding(8)
    };

    public static void Add(this TableLayoutPanel layout, Control control, bool fill = false)
    {
        layout.RowStyles.Add(fill ? new RowStyle(SizeType.Percent, 100) : new RowStyle(SizeType.AutoSize));
        layout.Controls.Add(control, 0, layout.RowStyles.Count - 1);
    }
}

internal sealed class MainForm : Form
{
    readonly List<SourcePanel> panels = [];
    readonly RelayPanel relay = new(Program.Config.LoadRelay());
    readonly TextBox account = new() { Width = 185, PlaceholderText = "留空用网络服务账户" };
    readonly TextBox password = new() { UseSystemPasswordChar = true, Width = 140 };
    // 预留最长文字的宽度，状态变化时右边的按钮不移动。
    readonly Label service = new() { AutoSize = true, MinimumSize = new Size(215, 0), Padding = new Padding(0, 6, 0, 0) };
    readonly TextBox status = new() { ReadOnly = true, Multiline = true, Dock = DockStyle.Fill, Height = 90, ScrollBars = ScrollBars.Vertical };
    readonly TextBox log = new() { ReadOnly = true, Multiline = true, Dock = DockStyle.Fill, ScrollBars = ScrollBars.Both, WordWrap = false };
    readonly System.Windows.Forms.Timer timer = new() { Interval = 3000 };
    readonly NotifyIcon tray = new();
    readonly EventWaitHandle? showRequest;
    RegisteredWaitHandle? showWait;
    bool exiting, hintShown;

    /// <param name="showRequest">再次打开程序时由新进程触发，让已有窗口重新显示</param>
    public MainForm(EventWaitHandle? showRequest = null)
    {
        this.showRequest = showRequest;
        Text = $"MicaCollector  ·  WinCC 只读采集  ·  {IntPtr.Size * 8} 位";
        Size = new Size(1090, 790);
        MinimumSize = new Size(970, 660);
        var layout = Ui.Stack();
        layout.Add(Ui.Row("服务账户", account, "密码", password, Ui.Button("安装并设为自动启动", () => ControlService("安装")),
            Ui.Button("卸载", () => ControlService("卸载"))));
        layout.Add(Ui.Row(Ui.Button("启动", () => ControlService("启动")), Ui.Button("停止", () => ControlService("停止")),
            service, Ui.Button("保存全部配置", () =>
            {
                Program.Config.Save(panels.Select(p => p.Current()).ToArray(), relay.Current());
                MessageBox.Show("配置已保存。若服务正在运行，请先停止再启动以应用更改。");
                return Task.CompletedTask;
            }), "修改后请保存并重启服务"));
        layout.Add(status);
        var tabs = new TabControl { Dock = DockStyle.Fill };
        foreach (var source in Program.Config.Load())
        {
            var panel = new SourcePanel(source);
            panels.Add(panel);
            tabs.TabPages.Add(new TabPage("来源 " + source.Code) { Controls = { panel } });
        }
        tabs.TabPages.Add(new TabPage("转发") { Controls = { relay } });
        tabs.TabPages.Add(new TabPage("最近日志") { Controls = { log } });
        layout.Add(tabs, true);
        Controls.Add(layout);
        timer.Tick += (_, _) => RefreshState();
        var menu = new ContextMenuStrip();
        menu.Items.Add("打开", null, (_, _) => ShowWindow());
        menu.Items.Add("退出", null, (_, _) => ExitProgram());
        tray.Icon = Icon;
        tray.ContextMenuStrip = menu;
        tray.MouseDoubleClick += (_, e) => { if (e.Button == MouseButtons.Left) ShowWindow(); };
        tray.Visible = true;
        timer.Start();
        RefreshState();
    }

    protected override void OnLoad(EventArgs e)
    {
        base.OnLoad(e);
        if (showRequest != null)
            showWait = ThreadPool.RegisterWaitForSingleObject(showRequest, (_, _) =>
            {
                try { BeginInvoke(ShowWindow); }
                catch (InvalidOperationException) { /* 窗口正在退出。 */ }
            }, null, Timeout.Infinite, false);
    }

    // 点关闭按钮只缩小到托盘。注销、关机和任务管理器结束时照常关闭，不能拦住系统。
    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        base.OnFormClosing(e);
        if (exiting || e.CloseReason != CloseReason.UserClosing) return;
        e.Cancel = true;
        Hide();
        if (hintShown) return;
        hintShown = true;
        tray.ShowBalloonTip(5000, "已缩小到托盘", "双击图标重新打开，右键图标可以退出。", ToolTipIcon.Info);
    }

    protected override void OnFormClosed(FormClosedEventArgs e)
    {
        showWait?.Unregister(null);
        timer.Dispose();
        tray.Visible = false;
        tray.ContextMenuStrip?.Dispose();
        tray.Dispose();
        base.OnFormClosed(e);
    }

    internal void ShowWindow()
    {
        if (IsDisposed) return;
        Show();
        if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal;
        Activate();
        RefreshState();
    }

    /// <summary>只退出界面，后台服务照常运行</summary>
    internal void ExitProgram()
    {
        // 有提示框没处理完时先让人处理，不能丢下它直接退出。
        if (Visible && !CanFocus) { Activate(); return; }
        exiting = true;
        Close();
    }

    async Task ControlService(string action)
    {
        if (action == "卸载" && MessageBox.Show("停止服务并卸载？保留配置和存档。", "卸载服务",
            MessageBoxButtons.YesNo) != DialogResult.Yes) return;
        try
        {
            if (action == "安装")
            {
                try { ServiceSetup.Install(account.Text.Trim(), password.Text); }
                finally { password.Clear(); }
            }
            else await Task.Run(() => ServiceSetup.Control(action));
        }
        catch (System.ServiceProcess.TimeoutException)
        {
            string state = action == "启动" ? "运行" : "停止";
            MessageBox.Show($"等待 25 秒后服务仍未进入{state}状态，请查看“最近日志”。", action + "超时");
        }
        catch (Exception e)
        {
            MessageBox.Show(ServiceChecks.Error(e), action + "失败", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        RefreshState();
    }

    void RefreshState()
    {
        bool running = false;
        try
        {
            using var controller = new ServiceController(Program.ServiceName);
            running = controller.Status == ServiceControllerStatus.Running;
            service.Text = (running ? "服务运行中" : controller.Status == ServiceControllerStatus.Stopped ? "服务已停止" : "服务切换中") +
                (controller.StartType == ServiceStartMode.Automatic ? "，开机自动启动" : "，开机不会自动启动");
        }
        catch { service.Text = "未安装或无法查询服务"; }
        tray.Text = "MicaCollector  " + service.Text;
        if (!Visible && IsHandleCreated) return; // 在托盘里不用读状态和日志
        var lines = new List<string>();
        foreach (var panel in panels)
        {
            var s = Program.ReadStatus(panel.Code);
            if (s == null) { lines.Add($"{panel.Code}   尚无状态记录"); continue; }
            var time = DateTimeOffset.FromUnixTimeMilliseconds(s.Progress.Updated);
            string state = !running || (DateTimeOffset.UtcNow - time).TotalSeconds > 60 ? "历史记录" :
                s.Progress.State switch { "running" => "采集中", "connecting" => "连接中", _ => "重试中" };
            lines.Add($"{panel.Code}   {state}   好点 {s.Progress.Good}/{s.Points}   发送失败 {s.SendFailures}   " +
                $"更新 {time.LocalDateTime:MM-dd HH:mm:ss}   最近错误 {s.LastError}");
        }
        foreach (var panel in panels.Where(p => p.AlarmsOn))
        {
            if (Program.ReadAlarms(panel.Code) is not { } a) { lines.Add($"{panel.Code} 故障消息   尚无状态记录"); continue; }
            var time = DateTimeOffset.FromUnixTimeMilliseconds(a.Updated);
            string state = !running || (DateTimeOffset.UtcNow - time).TotalSeconds > 60 ? "历史记录" :
                a.State switch { "running" => "接收中", "connecting" => "连接中", _ => "重试中" };
            lines.Add($"{panel.Code} 故障消息   {state}   未恢复 {a.Active}   已收 {a.Received}   发送失败 {a.SendFailures}   更新 {time.LocalDateTime:MM-dd HH:mm:ss}   {a.Error}");
        }
        lines.AddRange(RelayPanel.Describe(Program.ReadRelay(), running));
        status.Lines = lines.ToArray();
        var logs = new StringBuilder();
        foreach (var name in panels.Select(p => p.Code.ToString()).Concat(panels.Where(p => p.AlarmsOn).Select(p => p.Code + ".alarms")).Prepend("replay").Prepend("relay").Prepend("service"))
        {
            try
            {
                using var file = new FileStream(Program.LogPath(name), FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
                file.Position = Math.Max(0, file.Length - 12000);
                using var reader = new StreamReader(file);
                if (file.Position > 0) reader.ReadLine();
                foreach (var line in reader.ReadToEnd().Split('\n').Where(x => x.Trim() != "").TakeLast(50).Reverse())
                    logs.AppendLine($"[{(name == "service" ? "服务" : name == "replay" ? "补发" : name == "relay" ? "转发" : name.Replace(".alarms", " 故障消息"))}] {line.TrimEnd()}");
            }
            catch (IOException) { }
        }
        if (log.Text != logs.ToString()) log.Text = logs.ToString();
    }
}

internal sealed class SourcePanel : UserControl
{
    readonly Source original;
    public char Code => original.Code;
    public bool AlarmsOn => enabled.Checked && alarms.Checked && protocol.SelectedIndex == 1;
    readonly CheckBox alarms = new() { Text = "采集 WinCC 故障消息", AutoSize = true };
    readonly ComboBox alarmProg = new() { Width = 260 };
    readonly CheckBox enabled = new() { Text = "启用", AutoSize = true };
    readonly ComboBox protocol = Ui.Options("OPC UA", "OPC DA");
    readonly ComboBox mode = Ui.Options("签名并加密", "仅签名", "无（None）");
    readonly ComboBox policy = Ui.Options("Basic256Sha256", "Aes128_Sha256_RsaOaep", "Aes256_Sha256_RsaPss");
    readonly ComboBox period = Ui.Options("1", "2", "5", "10");
    readonly TextBox address = new() { Width = 335 };
    readonly TextBox prog = new() { Width = 200 };
    readonly TextBox user = new() { Width = 135, PlaceholderText = "留空为匿名" };
    readonly TextBox password = new() { Width = 135, UseSystemPasswordChar = true };
    readonly TextBox target = new() { Width = 155, PlaceholderText = "192.0.2.10" };
    readonly NumericUpDown port = new() { Width = 80, Minimum = 1, Maximum = 65535 };
    readonly TextBox key = new() { Width = 360, UseSystemPasswordChar = true };
    readonly DataGridView grid = new()
    {
        Dock = DockStyle.Fill, AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill,
        AllowUserToAddRows = true, AllowUserToDeleteRows = true, BackgroundColor = SystemColors.Window
    };
    readonly DateTimePicker start = DateBox(DateTime.Now.AddHours(-1));
    readonly DateTimePicker end = DateBox(DateTime.Now);
    readonly Label result = new() { AutoSize = true, Padding = new Padding(0, 6, 0, 0) };
    CancellationTokenSource? replay;
    string fingerprint;

    static DateTimePicker DateBox(DateTime time) => new()
        { Format = DateTimePickerFormat.Custom, CustomFormat = "yyyy-MM-dd HH:mm:ss", Width = 180, Value = time };

    public SourcePanel(Source s)
    {
        original = s;
        Dock = DockStyle.Fill;
        enabled.Checked = s.Enabled;
        protocol.SelectedIndex = s.Protocol == "ua" ? 0 : 1;
        period.Text = s.PeriodSeconds.ToString();
        period.Width = 60;
        mode.Width = 114;
        policy.Width = 195;
        mode.SelectedIndex = s.SecurityMode switch { "Sign" => 1, "None" => 2, _ => 0 };
        policy.Text = s.Policy;
        address.Text = s.Address;
        prog.Text = s.ProgId;
        alarms.Checked = s.Alarms;
        alarmProg.Text = s.AlarmProgId;
        user.Text = s.User;
        password.Text = s.Password;
        target.Text = s.Target;
        port.Value = s.Port;
        key.Text = s.Key;
        fingerprint = s.TrustedSha256;
        var layout = Ui.Stack();
        layout.Add(Ui.Row(enabled, "协议", protocol, "地址", address, "周期（秒）", period));
        var da = Ui.Row("服务器 ProgID", prog, "地址填远程主机名或 IP，使用运行账户的 DCOM 权限");
        var ua = Ui.Row("安全模式", mode, "策略", policy, "用户", user, "密码", password);
        var ae = Ui.Row(alarms, "报警服务器 ProgID", alarmProg, Ui.Button("查找", FindAlarmServers), Ui.Button("检查报警接口", InspectAlarms));
        layout.Add(da);
        layout.Add(ae);
        layout.Add(ua);
        var warning = new Label
        {
            AutoSize = true, ForeColor = Color.Firebrick,
            Text = "警告：None 不加密、不验证身份。仅可匿名连接，数据可能被窃听或篡改。"
        };
        layout.Add(warning);
        void Switch()
        {
            ua.Visible = protocol.SelectedIndex == 0;
            da.Visible = ae.Visible = protocol.SelectedIndex == 1;
            warning.Visible = protocol.SelectedIndex == 0 && mode.SelectedIndex == 2;
            user.Enabled = password.Enabled = policy.Enabled = mode.SelectedIndex != 2;
            address.PlaceholderText = protocol.SelectedIndex == 0 ? "opc.tcp://192.0.2.20:4862" : "192.0.2.20";
        }
        Switch();
        mode.SelectedIndexChanged += (_, _) => Switch();
        protocol.SelectedIndexChanged += (_, _) => Switch();
        address.TextChanged += (_, _) => fingerprint = "";
        layout.Add(Ui.Row("MICA 服务器 IP", target, "UDP 端口", port, "Base64 密钥", key));
        layout.Add(Ui.Row(Ui.Button("测试连接并试读", () => Probe(false)), Ui.Button("浏览并勾选", () => Probe(true)),
            Ui.Button("导入 CSV", () => Csv(true)), Ui.Button("导出 CSV", () => Csv(false)),
            $"最多 {PointFile.MaxPoints} 点。选中整行按 Delete 删除。"));
        grid.Columns.Add("id", "位号（DA ItemID 或 UA NodeId）");
        grid.Columns[0].FillWeight = 220;
        grid.Columns.Add("alias", "别名");
        grid.Columns.Add("unit", "单位");
        grid.Columns.Add(new DataGridViewCheckBoxColumn { Name = "switch", HeaderText = "开关量", FillWeight = 65 });
        foreach (DataGridViewColumn c in grid.Columns) c.SortMode = DataGridViewColumnSortMode.NotSortable;
        foreach (var tag in s.Tags) grid.Rows.Add(tag.ItemID, tag.Alias, tag.Unit, tag.Kind == 2);
        layout.Add(grid, true);
        layout.Add(Ui.Row("本机时间", start, "至", end, Ui.Button("按已保存配置补发", Replay),
            Ui.Button("取消补发", () => { replay?.Cancel(); return Task.CompletedTask; }), result));
        Controls.Add(layout);
        Disposed += (_, _) => replay?.Cancel();
    }

    Tag[] Tags()
    {
        grid.EndEdit();
        var tags = grid.Rows.Cast<DataGridViewRow>().Where(row => !row.IsNewRow).Select(row =>
        {
            string Field(int i) => row.Cells[i].Value?.ToString()?.Trim() ?? "";
            return new Tag(Field(0), Field(1), Field(2), row.Cells[3].Value is true ? (byte)2 : (byte)1);
        }).ToArray();
        PointFile.Validate(tags);
        return tags;
    }

    public Source Current() => original with
    {
        Enabled = enabled.Checked, Protocol = protocol.SelectedIndex == 0 ? "ua" : "da",
        PeriodSeconds = int.Parse(period.Text), Address = address.Text.Trim(), ProgId = prog.Text.Trim(),
        Alarms = alarms.Checked, AlarmProgId = alarmProg.Text.Trim(),
        SecurityMode = mode.SelectedIndex switch { 1 => "Sign", 2 => "None", _ => "SignAndEncrypt" },
        Policy = mode.SelectedIndex == 2 ? "None" : policy.Text,
        User = mode.SelectedIndex == 2 ? "" : user.Text.Trim(),
        Password = mode.SelectedIndex == 2 ? "" : password.Text,
        TrustedSha256 = mode.SelectedIndex == 2 ? "" : fingerprint, Target = target.Text.Trim(), Port = (int)port.Value, Key = key.Text.Trim(), Tags = Tags()
    };

    async Task FindAlarmServers()
    {
        string host = address.Text.Trim();
        var names = await Task.Run(() => AeReader.Servers(host));
        string old = alarmProg.Text;
        alarmProg.Items.Clear();
        alarmProg.Items.AddRange(names.ToArray());
        alarmProg.Text = old == "" && names.Count == 1 ? names[0] : old;
        MessageBox.Show(names.Count == 0 ? "这台电脑上没有找到 OPC A&E 报警服务器。" : $"找到 {names.Count} 个，请在下拉框里选择：\n{string.Join("\n", names)}");
    }

    async Task InspectAlarms()
    {
        string host = address.Text.Trim(), id = alarmProg.Text.Trim();
        if (host == "" || id == "") throw new ArgumentException("请先填写地址和报警服务器 ProgID");
        string text = await Task.Run(() => AeReader.Inspect(host, id));
        using var dialog = new Form { Text = "检查报警接口（只读，不保存、不发送）", Size = new Size(860, 600), StartPosition = FormStartPosition.CenterParent };
        var layout = Ui.Stack();
        layout.Add(new TextBox { Text = text, Multiline = true, ReadOnly = true, Dock = DockStyle.Fill, ScrollBars = ScrollBars.Both, WordWrap = false }, true);
        layout.Add(Ui.Row(Ui.Button("复制全部", () => { Clipboard.SetText(text); return Task.CompletedTask; })));
        dialog.Controls.Add(layout);
        dialog.ShowDialog(this);
    }

    Task Csv(bool load)
    {
        using FileDialog dialog = load ? new OpenFileDialog() : new SaveFileDialog();
        dialog.Filter = "点表 CSV|*.csv";
        if (dialog.ShowDialog(this) != DialogResult.OK) return Task.CompletedTask;
        if (load)
        {
            var tags = PointFile.Load(dialog.FileName);
            if (grid.Rows.Count > 1 && MessageBox.Show("替换当前列表？", "导入", MessageBoxButtons.YesNo) != DialogResult.Yes)
                return Task.CompletedTask;
            grid.Rows.Clear();
            foreach (var tag in tags) grid.Rows.Add(tag.ItemID, tag.Alias, tag.Unit, tag.Kind == 2);
        }
        else PointFile.Save(dialog.FileName, Tags());
        return Task.CompletedTask;
    }

    async Task Probe(bool browse)
    {
        var source = Current();
        bool Confirm(ServerIdentity cert) => (bool)Invoke(() => MessageBox.Show(this,
            $"请和服务器管理员核对证书后再选择信任。\n主题 {cert.Subject}\n颁发者 {cert.Issuer}\n到期 {cert.Expires:g}\n" +
            $"SHA-256\n{cert.Sha256}\n\n信任此证书？", "确认 UA 服务器身份", MessageBoxButtons.YesNo,
            MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) == DialogResult.Yes);
        var reader = Program.Reader(source, Confirm);
        try { await ProbeReader(reader, source, browse); }
        finally { await Task.Run(async () => await reader.DisposeAsync()); }
    }

    async Task ProbeReader(IReader reader, Source source, bool browse)
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(90));
        await Task.Run(() => reader.ConnectAsync(timeout.Token));
        if (reader is UaReader ua && address.Text.Trim() == source.Address) fingerprint = ua.Fingerprint;
        if (!browse)
        {
            string summary = "连接成功。";
            if (source.Tags.Length != 0)
            {
                var values = await Task.Run(() => reader.ReadAsync(source.Tags, timeout.Token));
                if (source.Protocol == "da")
                {
                    await Task.Delay(source.PeriodSeconds * 1000, timeout.Token);
                    values = await Task.Run(() => reader.ReadAsync(source.Tags, timeout.Token));
                }
                // 试读期间用户可能编辑了表格，按位号匹配，不覆盖坏点的手工选择。
                var good = source.Tags.Zip(values).Where(pair => pair.Second.Good)
                    .ToDictionary(pair => pair.First.ItemID, pair => pair.Second.Value is bool);
                foreach (DataGridViewRow row in grid.Rows)
                    if (good.TryGetValue(row.Cells[0].Value?.ToString()?.Trim() ?? "", out bool kind))
                        row.Cells[3].Value = kind;
                summary += $"好点 {good.Count}/{values.Length}，已识别好点的开关量类型。";
            }
            MessageBox.Show(summary + "请核对并保存配置。");
            return;
        }
        using var dialog = new BrowseForm(reader, Tags());
        if (dialog.ShowDialog(this) != DialogResult.OK) return;
        foreach (var item in dialog.Selected) grid.Rows.Add(item.Id, item.Name, "");
    }

    async Task Replay()
    {
        var s = Program.Config.Load().Single(x => x.Code == Code) with { Enabled = true };
        s.Validate();
        long Ms(DateTimePicker box) => new DateTimeOffset(box.Value).ToUnixTimeSeconds() * 1000;
        long a = Ms(start), b = Ms(end);
        using var cancel = new CancellationTokenSource();
        replay = cancel;
        result.Text = "正在补发…";
        try
        {
            using var output = new UdpOutput(s.Target, s.Port);
            using var archive = new Archive(Program.Store(Code), s.ArchiveDays, s.ArchiveBytes);
            var sender = new Delivery(s, output.Send, m => Program.Log("replay", m));
            int total = await Task.Run(() => sender.ReplayAsync(archive.Replay(a, b).Concat(Program.AlarmStore(Code).Replay(a, b)), cancel.Token));
            result.Text = $"共 {total} 包，失败 {sender.Failures}";
        }
        catch { result.Text = "补发中止"; throw; }
        finally { replay = null; }
    }
}
