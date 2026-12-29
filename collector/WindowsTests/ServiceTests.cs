using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.ServiceProcess;
using Microsoft.Win32;

namespace MicaCollector;

// 仅在一次性的 Windows CI 机器上运行，使用刚发布的单文件和真实服务管理器。
internal static class ServiceTests
{
    static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
        Console.WriteLine("通过  " + message);
    }

    static void WaitUntil(Func<bool> ready, string message, int seconds = 35) =>
        Check(SpinWait.SpinUntil(ready, TimeSpan.FromSeconds(seconds)), message);

    static void CheckStartBlocked(string expected)
    {
        try { ServiceSetup.Control("启动"); }
        catch (Exception e) when (ServiceChecks.Error(e).Contains(expected))
        {
            Check(true, "阻止启动并提示 " + expected);
            return;
        }
        throw new InvalidOperationException("未阻止启动，预期提示 " + expected);
    }

    static IEnumerable<Control> Children(Control parent) =>
        parent.Controls.Cast<Control>().SelectMany(c => Children(c).Prepend(c));

    sealed class ManyItems : IReader
    {
        public Task ConnectAsync(CancellationToken token) => Task.CompletedTask;
        public Task<List<BrowseItem>> BrowseAsync(string? parent, CancellationToken token) =>
            Task.FromResult(Enumerable.Range(1, PointFile.MaxPoints).Select(i => new BrowseItem($"DEMO_{i:0000}", $"DEMO_{i:0000}", true)).ToList());
        public Task<Reading[]> ReadAsync(Tag[] tags, CancellationToken token) => throw new NotSupportedException();
        public ValueTask DisposeAsync() => ValueTask.CompletedTask;
    }

    /// <summary>几千个点不可能一个个勾</summary>
    static void TestBrowse()
    {
        using var form = new BrowseForm(new ManyItems(), [new Tag("DEMO_0001")]);
        form.Show();
        var tree = Children(form).OfType<TreeView>().Single();
        WaitUntil(() => { Application.DoEvents(); return tree.Nodes.Count == PointFile.MaxPoints && !form.UseWaitCursor; }, "列出 5000 个变量");
        var search = Children(form).OfType<TextBox>().Single();
        var pick = Children(form).OfType<Button>().Single(b => b.Text == "勾选全部符合项");
        search.Text = "demo_01";
        pick.PerformClick();
        Check(form.Selected.Count() == 100, "只勾选符合查找内容的变量");
        search.Text = "";
        pick.PerformClick();
        Check(form.Selected.Count() == PointFile.MaxPoints - 1, "勾选其余变量，已在点表里的不重复加");
        Check(Children(form).OfType<Button>().Single(b => b.Text == "添加勾选项").Enabled, "正好到上限可以添加");
    }

    /// <summary>按 Windows 的内存布局造一条事件，经真正的 COM 接口回调</summary>
    static void TestAlarmSink()
    {
        var strings = new List<IntPtr>();
        IntPtr Text(string s) { var p = System.Runtime.InteropServices.Marshal.StringToCoTaskMemUni(s); strings.Add(p); return p; }
        int variant = Marshal.SizeOf<NativeVariant>();
        IntPtr values = Marshal.AllocCoTaskMem(2 * variant), row = Marshal.AllocCoTaskMem(Marshal.SizeOf<NativeEvent>());
        Marshal.GetNativeVariantForObject("故障", values);
        Marshal.GetNativeVariantForObject(1207, values + variant);
        long time = new DateTime(2026, 12, 29, 8, 0, 0, 250, DateTimeKind.Utc).ToFileTimeUtc();
        Marshal.StructureToPtr(new NativeEvent
        {
            ChangeMask = 1, NewState = 3, Source = Text("DEMO_PUMP"), Message = Text("DEMO 泵过载"), Condition = Text("ALARM"),
            LowTime = (uint)time, HighTime = (uint)(time >> 32), Type = 4, Category = 7, Severity = 800, AttributeCount = 2, Attributes = values
        }, row, false);
        RawAlarm? got = null;
        var sink = new AeSink((rows, _, _) => got = rows.Single(), new Dictionary<int, string[]> { [7] = ["CLASSNAME", "MSGNR"] });
        var unknown = Marshal.GetComInterfaceForObject(sink, typeof(IAeSink));
        try
        {
            // 虚表第 4 项就是 OnEvent。直接按函数指针调用，和报警服务器调用时一样。
            var call = Marshal.GetDelegateForFunctionPointer<OnEventCall>(Marshal.ReadIntPtr(Marshal.ReadIntPtr(unknown), 3 * IntPtr.Size));
            Check(call(unknown, 1, 0, 0, 1, row) == 0, "报警回调返回成功");
        }
        finally { Marshal.Release(unknown); }
        Check(got is { Source: "DEMO_PUMP", Message: "DEMO 泵过载", Condition: "ALARM", Severity: 800, NewState: 3, ActiveMs: 0 } &&
            got.TimeMs == new DateTimeOffset(DateTime.FromFileTimeUtc(time)).ToUnixTimeMilliseconds() &&
            got.Attributes["CLASSNAME"] == "故障" && got.Attributes["MSGNR"] == "1207", "解析报警的文字、时间和属性");
        foreach (var p in strings) Marshal.FreeCoTaskMem(p);
        Marshal.FreeCoTaskMem(values);
        Marshal.FreeCoTaskMem(row);
    }

    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate int OnEventCall(IntPtr self, int client, int refresh, int last, int count, IntPtr events);

    static void TestMainForm()
    {
        using var form = new MainForm();
        form.Show();
        Check(Children(form).OfType<Label>().Any(c => c.Visible && c.Text.Contains("开机自动启动")),
            "安装后界面显示开机自动启动");
        form.Close();
        Check(!form.Visible && !form.IsDisposed, "关闭只隐藏窗口");
        form.ShowWindow();
        Check(form.Visible, "重新显示隐藏的窗口");
        form.ExitProgram();
        Check(form.IsDisposed, "退出程序真正关闭窗口");
    }

    [DllImport("user32.dll", EntryPoint = "PostMessageW")]
    static extern bool PostMessage(IntPtr window, uint message, IntPtr wParam, IntPtr lParam);

    static void TestTray(string exe)
    {
        using var first = Process.Start(exe)!;
        try
        {
            IntPtr MainWindow()
            {
                first.Refresh(); // MainWindowHandle 会缓存上次找到的可见窗口。
                if (first.HasExited)
                    throw new InvalidOperationException($"原界面进程意外退出，退出码 {first.ExitCode}");
                return first.MainWindowHandle;
            }

            WaitUntil(() => MainWindow() != IntPtr.Zero, "无参数启动显示主窗口");
            var window = first.MainWindowHandle;
            // 和点关闭按钮一样发 WM_SYSCOMMAND / SC_CLOSE。CloseMainWindow 发 WM_CLOSE，会被当成任务管理器结束，程序照常退出。
            Check(PostMessage(window, 0x112, 0xF060, 0), "点主窗口的关闭按钮");
            WaitUntil(() => MainWindow() == IntPtr.Zero, "关闭后界面进程仍在，主窗口隐藏");

            using var second = Process.Start(exe)!;
            try
            {
                WaitUntil(() => second.HasExited, "第二个界面进程在 5 秒内退出", seconds: 5);
                Check(second.ExitCode == 0, "第二个界面进程退出码为 0");
                WaitUntil(() => MainWindow() == window, "原进程重新显示同一主窗口");
            }
            finally { if (!second.HasExited) second.Kill(); second.WaitForExit(); }
        }
        finally { if (!first.HasExited) first.Kill(); first.WaitForExit(); }
    }

    /// <summary>只启用转发时，服务能收到操作员站的包并原样发出</summary>
    static void TestRelay(Source source, string exe)
    {
        ServiceSetup.Control("停止");
        using var mica = new UdpClient(new IPEndPoint(IPAddress.Parse("127.0.0.3"), 0));
        mica.Client.ReceiveTimeout = 500;
        var relay = new RelaySettings
        {
            Enabled = true, ListenIp = "127.0.0.1", ListenPort = 15100, Target = "127.0.0.3",
            TargetPort = ((IPEndPoint)mica.Client.LocalEndPoint!).Port, Stations = [new('A', "127.0.0.2")]
        };
        using (var panel = new RelayPanel(relay))
            Check(panel.Current() is { ListenIp: "127.0.0.1", Stations: [{ Code: 'A', Ip: "127.0.0.2" }] }, "转发页读写配置");
        Program.Config.Save([source with { Enabled = false }], relay);
        ServiceSetup.Control("启动", exe);
        WaitUntil(() => Program.ReadRelay() is { Listening: true }, "只启用转发时服务拉起转发子进程");
        using var station = new UdpClient(new IPEndPoint(IPAddress.Parse("127.0.0.2"), 0));
        var packet = new Sealer(Convert.FromBase64String(source.Key), 'A').Seal(new byte[60]);
        byte[]? got = null;
        WaitUntil(() =>
        {
            station.Send(packet, new IPEndPoint(IPAddress.Loopback, 15100));
            var from = new IPEndPoint(IPAddress.Any, 0);
            try { got = mica.Receive(ref from); } catch (SocketException) { }
            return got != null;
        }, "转发子进程发出数据");
        Check(got!.SequenceEqual(packet) && station.Available == 0, "转发内容不变，也不回包");
        Program.Config.Save([source with { Enabled = false }], relay with { Enabled = false });
        ServiceSetup.Control("停止");
        ServiceSetup.Control("启动", exe);
        WaitUntil(() => !File.Exists(Program.RelayStatusPath), "停用转发后清除旧状态");
        using var manual = Process.Start(exe, "--relay")!;
        try { Check(manual.WaitForExit(10000) && manual.ExitCode != 0, "停用后不能再启动转发"); }
        finally { if (!manual.HasExited) manual.Kill(); }
    }

    [STAThread]
    static void Main(string[] args)
    {
        if (Environment.GetEnvironmentVariable("GITHUB_ACTIONS") != "true" ||
            Environment.GetEnvironmentVariable("MICA_CI_RUNNER") != "github-hosted" ||
            Directory.Exists(Settings.Root) || ServiceController.GetServices().Any(s => s.ServiceName == Program.ServiceName))
            throw new InvalidOperationException("仅允许在没有安装采集端的 GitHub 托管测试机上运行");
        var directory = Directory.CreateTempSubdirectory("DEMO_Mica_");
        string exe = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
            directory.Name, "MicaCollector.exe");
        Directory.CreateDirectory(Path.GetDirectoryName(exe)!);
        File.Copy(args.Single(), exe);
        ServiceSetup.PrepareDirectory();
        bool installed = false;
        try
        {
            var source = new Source
            {
                Code = 'A', Enabled = true, Address = "opc.tcp://localhost:1", SecurityMode = "None", Policy = "None",
                Tags = [new("ns=2;s=DEMO_SWITCH", Kind: 2)], Target = IPAddress.Loopback.ToString(),
                Key = Convert.ToBase64String(RandomNumberGenerator.GetBytes(32))
            };
            using (var panel = new SourcePanel(source))
            {
                Check(Children(panel).Any(c => c.Visible && c.Text.Contains("不加密、不验证身份")), "None 警告可见");
                Check(Children(panel).OfType<TextBox>().Count(t => !t.Enabled) == 2, "None 禁用账号和密码");
            }

            Program.Config.Save([source with { Enabled = false }]);
            CheckStartBlocked("错误码 1060");
            ServiceSetup.Install("", "", exe);
            installed = true;
            // 当前程序是测试工具，服务登记的是复制到安装目录的发布版。
            CheckStartBlocked("服务登记的程序和当前打开的程序不同");
            string key = @$"HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Services\{Program.ServiceName}";
            Check(Registry.GetValue(key, "DelayedAutoStart", 0) is 1, "安装时启用延迟启动");
            Check(Registry.GetValue(key, "FailureActions", null) is byte[] { Length: > 0 }, "安装时注册失败恢复动作");
            using var service = new ServiceController(Program.ServiceName);
            service.Start();
            service.WaitForStatus(ServiceControllerStatus.Running, TimeSpan.FromSeconds(30));
            Thread.Sleep(2000);
            service.Refresh();
            Check(service.Status == ServiceControllerStatus.Running && Program.ReadStatus('A') == null,
                "未启用来源时服务保持空闲");
            ServiceSetup.Control("停止");
            WaitUntil(() => Process.GetProcessesByName(Program.ServiceName).Length == 0, "服务停止后退出进程");
            File.Copy(args.Single(), exe, true);
            Check(Program.Config.Load().Single().Key == source.Key, "原地覆盖后保留 DPAPI 配置");
            Program.Config.Save([source]);

            // 两个同身份进程竞争同一路，后者应在打开存档前退出。
            using (var first = Process.Start(exe, "--worker A")!)
            {
                try
                {
                    WaitUntil(() => Program.ReadStatus('A')?.Pid == first.Id, "独立子进程写入进度");
                    using var second = Process.Start(exe, "--worker A")!;
                    try { Check(second.WaitForExit(10000) && second.ExitCode == 3, "同路互斥"); }
                    finally { if (!second.HasExited) second.Kill(); }
                }
                finally { if (!first.HasExited) first.Kill(); first.WaitForExit(); }
            }
            // 没有 OPC 服务器也要能启动子进程，再报连接错误并重试。COM 安全设置太晚时会在写状态前退出。
            File.Delete(Program.Status('A'));
            Program.Config.Save([source with { Protocol = "da", Address = "127.0.0.1", ProgId = "DEMO.Missing" }]);
            ServiceSetup.Control("启动", exe);
            WaitUntil(() => Program.ReadStatus('A') != null, "服务能启动 OPC DA 采集子进程");
            ServiceSetup.Control("停止");
            // 没有报警服务器：故障消息子进程不能退出，要报错并一直重试，数值采集不受影响。
            File.Delete(Program.Status('A'));
            Program.Config.Save([source with { Protocol = "da", Address = "127.0.0.1", ProgId = "DEMO.Missing", Alarms = true, AlarmProgId = "DEMO.Missing.AE" }]);
            ServiceSetup.Control("启动", exe);
            WaitUntil(() => Program.ReadAlarms('A') is { State: "error", Error.Length: > 0 }, "故障消息子进程报告连不上");
            WaitUntil(() => Program.ReadStatus('A') is { } worker && worker.Pid != Program.ReadAlarms('A')!.Pid, "故障消息和数值采集是两个进程");
            ServiceSetup.Control("停止");
            Check(File.ReadAllText(Program.LogPath("A.alarms")).Contains("故障消息子进程已停止"), "停止服务时故障消息子进程自己收尾退出");
            Program.Config.Save([source]);
            File.Delete(Program.Status('A'));
            ServiceSetup.Control("启动", exe);
            WaitUntil(() => Program.ReadStatus('A') != null, "覆盖程序后服务能启动并采集");
            using var worker = Process.GetProcessById(Program.ReadStatus('A')!.Pid);
            using var parent = Process.GetProcessesByName(Program.ServiceName).Single(p => p.Id != worker.Id);
            parent.Kill();
            Check(worker.WaitForExit(15000), "服务异常退出后原子进程自行结束");
            WaitUntil(() => Program.ReadStatus('A') is { } s && s.Pid != worker.Id, "系统自动重启服务并拉起新子进程");
            Check(Process.GetProcessesByName(Program.ServiceName).Length == 2, "只有一个服务和一个子进程");
            TestRelay(source, exe);
            // 所有进程数断言和 exe 覆盖都已完成，服务尚未卸载。
            TestBrowse();
            TestAlarmSink();
            TestMainForm();
            TestTray(exe);
        }
        catch
        {
            foreach (var file in Directory.EnumerateFiles(Settings.Root, "*.log"))
                Console.Error.WriteLine(File.ReadAllText(file));
            throw;
        }
        finally
        {
            if (installed) ServiceSetup.Control("卸载");
            directory.Delete();
        }
    }
}
