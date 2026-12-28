using System.Net.NetworkInformation;
using System.Net.Sockets;

namespace MicaCollector;

/// <summary>“转发”页：操作员站采集时，本机把包原样发给 MICA</summary>
internal sealed class RelayPanel : UserControl
{
    readonly CheckBox enabled = new() { Text = "启用", AutoSize = true };
    readonly ComboBox listen = new() { Width = 260 };
    readonly NumericUpDown listenPort = new() { Width = 80, Minimum = 1, Maximum = 65535 };
    readonly TextBox target = new() { Width = 155, PlaceholderText = "192.0.2.10" };
    readonly NumericUpDown targetPort = new() { Width = 80, Minimum = 1, Maximum = 65535 };
    readonly DataGridView grid = new()
    {
        Dock = DockStyle.Fill, AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill,
        AllowUserToAddRows = true, AllowUserToDeleteRows = true, BackgroundColor = SystemColors.Window
    };

    public RelayPanel(RelaySettings s)
    {
        Dock = DockStyle.Fill;
        enabled.Checked = s.Enabled;
        // 选项带网卡名，免得选成办公网那一块。
        foreach (var adapter in NetworkInterface.GetAllNetworkInterfaces())
            foreach (var ip in adapter.GetIPProperties().UnicastAddresses)
                if (ip.Address.AddressFamily == AddressFamily.InterNetwork && adapter.NetworkInterfaceType != NetworkInterfaceType.Loopback)
                    listen.Items.Add($"{ip.Address}（{adapter.Name}）");
        listen.Text = listen.Items.Cast<string>().FirstOrDefault(x => Address(x) == s.ListenIp) ?? s.ListenIp;
        listenPort.Value = s.ListenPort;
        target.Text = s.Target;
        targetPort.Value = s.TargetPort;
        grid.Columns.Add("code", "代号（A、B…）");
        grid.Columns.Add("ip", "操作员站 IP");
        foreach (var station in s.Stations) grid.Rows.Add(station.Code.ToString(), station.Ip);
        var layout = Ui.Stack();
        layout.Add(Ui.Row("只有采集机读不到 WinCC、改由操作员站采集时才用。本机只把收到的数据原样发给 MICA，不需要密钥。"));
        layout.Add(Ui.Row(enabled, "监听 IP（选生产网网卡）", listen, "端口", listenPort));
        layout.Add(Ui.Row("MICA IP", target, "端口", targetPort, Ui.Button("复制防火墙命令", () =>
        {
            Clipboard.SetText(Current().FirewallCommand(Environment.ProcessPath!));
            MessageBox.Show("已复制。请粘贴到管理员 PowerShell 里运行，只放行下面登记的操作员站。\nIP、端口或程序位置变了，要重新复制运行。");
            return Task.CompletedTask;
        }), "代号不能同时在本机启用采集"));
        layout.Add(grid, true);
        Controls.Add(layout);
    }

    static string Address(string text) => text.Split('（')[0].Trim();

    public RelaySettings Current()
    {
        grid.EndEdit();
        var stations = new List<Station>();
        foreach (DataGridViewRow row in grid.Rows)
        {
            string code = row.Cells[0].Value?.ToString()?.Trim().ToUpperInvariant() ?? "", ip = row.Cells[1].Value?.ToString()?.Trim() ?? "";
            if (code == "" && ip == "") continue;
            if (code.Length != 1) throw new ArgumentException("转发页的代号必须是一个字母");
            stations.Add(new(code[0], ip));
        }
        return new()
        {
            Enabled = enabled.Checked, ListenIp = Address(listen.Text), ListenPort = (int)listenPort.Value,
            Target = target.Text.Trim(), TargetPort = (int)targetPort.Value, Stations = stations.ToArray()
        };
    }

    public static IEnumerable<string> Describe(RelayStatus? s, bool running)
    {
        static string Time(long ms) => ms == 0 ? "还没有" : DateTimeOffset.FromUnixTimeMilliseconds(ms).LocalDateTime.ToString("MM-dd HH:mm:ss");
        if (s == null) yield break;
        bool live = running && DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() - s.Updated < 60000;
        if (running && !live) yield break; // 停用转发后留下的旧状态
        yield return $"转发   {(!live ? "历史记录" : s.Listening ? "接收中" : "不能接收")}   发送失败 {s.SendFailures}   {s.Error}" +
            (s.UnknownIp == "" ? "" : $"   没登记的 {s.UnknownIp}（{Time(s.UnknownMs)}）");
        foreach (var c in s.Stations)
            yield return $"转发 {c.Code}   {c.Ip}   已转发 {c.Forwarded}   最后 {Time(c.LastMs)}   拒收 {c.Rejected}   {c.Reason}";
    }
}
