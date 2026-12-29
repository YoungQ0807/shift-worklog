using System.Diagnostics;
using System.Runtime.InteropServices;
using System.ServiceProcess;
using System.Text.Json;

namespace MicaCollector;

internal record WorkerStatus(int Pid, Progress Progress, int Points, long SendFailures, long Oldest, string LastError);

internal static class Program
{
    internal const string ServiceName = "MicaCollector";
    internal static readonly Settings Config = new(Path.Combine(Settings.Root, "config.json"), new MachineSecrets());
    internal static string Status(char code) => Path.Combine(Settings.Root, $"{code}.status.json");
    internal static string LogPath(string name) => Path.Combine(Settings.Root, name + ".log");
    internal static string Store(char code) => Path.Combine(Settings.Root, "archive", code.ToString());
    internal static string Pki(char code) => Path.Combine(Settings.Root, "pki", code.ToString());
    internal static IReader Reader(Source source, Func<ServerIdentity, bool>? confirm = null) =>
        source.Protocol == "da" ? new DaReader(source) : new UaReader(source, Pki(source.Code), confirm);

    internal static readonly string RelayStatusPath = Path.Combine(Settings.Root, "relay.status.json");
    internal static string AlarmStatusPath(char code) => Path.Combine(Settings.Root, $"{code}.alarms.status.json");
    internal static AlarmStatus? ReadAlarms(char code) => ReadStatus<AlarmStatus>(AlarmStatusPath(code));
    internal static AlarmLog AlarmStore(char code) => new(Path.Combine(Store(code), "alarms"));
    internal static WorkerStatus? ReadStatus(char code) => ReadStatus<WorkerStatus>(Status(code));
    internal static RelayStatus? ReadRelay() => ReadStatus<RelayStatus>(RelayStatusPath);

    static T? ReadStatus<T>(string path) where T : class
    {
        try
        {
            using var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
            return JsonSerializer.Deserialize<T>(file);
        }
        catch (Exception) { return null; }
    }

    static readonly object LogLock = new();
    internal static void Log(string name, string message)
    {
        lock (LogLock)
        {
            try
            {
                string path = LogPath(name);
                if (File.Exists(path) && new FileInfo(path).Length >= 2_000_000)
                    File.Move(path, path + ".1", true);
                File.AppendAllText(path, $"{DateTime.Now:yyyy-MM-dd HH:mm:ss}  {message}\r\n");
            }
            catch (Exception) { /* 磁盘故障时仍继续采集。 */ }
        }
    }

    // 服务非正常退出时也结束子进程，避免重启后两个进程写同一个小时文件。
    static Process? ObserveService()
    {
        string? id = Environment.GetEnvironmentVariable("MICA_SERVICE_PID");
        if (id == null) return null;
        var parent = Process.GetProcessById(int.Parse(id));
        // 绑定进程句柄并核对创建时间，防止启动窗口中 PID 被别的进程复用。
        parent.Exited += (_, _) => Process.GetCurrentProcess().Kill();
        parent.EnableRaisingEvents = true;
        if (parent.HasExited || parent.StartTime.ToUniversalTime().Ticks.ToString() !=
            Environment.GetEnvironmentVariable("MICA_SERVICE_START"))
            throw new InvalidOperationException("父服务已退出或进程身份已改变");
        return parent;
    }

    // 允许已有窗口的进程把自己放到最前面。
    [DllImport("user32.dll")] static extern bool AllowSetForegroundWindow(int processId);

    [STAThread]
    static int Main(string[] args)
    {
        try
        {
            switch (args)
            {
                case []:
                    ServiceSetup.PrepareDirectory();
                    DaReader.Initialize();
                    // 窗口可能缩在托盘里。再次打开时叫出已有窗口，避免两个窗口互相覆盖配置。
                    using (var show = new EventWaitHandle(false, EventResetMode.AutoReset, @"Local\MicaCollector.ShowWindow", out bool first))
                    {
                        if (!first)
                        {
                            AllowSetForegroundWindow(-1);
                            show.Set();
                            break;
                        }
                        ApplicationConfiguration.Initialize();
                        Application.Run(new MainForm(show));
                    }
                    break;
                case ["--service"]:
                    ServiceBase.Run(new CollectorService());
                    break;
                case ["--worker", { Length: 1 } code] when code[0] is >= 'A' and <= 'Z':
                {
                    // 必须最先做：后面读配置、查网卡时 Windows 可能已经用默认设置初始化 COM 安全，再设就报 0x80010119。
                    // 这时还不知道协议，OPC UA 也一起设，不受影响。
                    DaReader.Initialize();
                    using var parent = ObserveService();
                    // 跨 Windows 会话互斥，锁的生命周期覆盖整个子进程的采集工作。
                    using var mutex = new Mutex(true, @$"Global\MicaCollector.Worker.{code}", out bool owner);
                    if (!owner)
                    {
                        Log("service", $"{code} 已有采集子进程，拒绝重复启动");
                        return 3;
                    }
                    var source = Config.Load(code[0]).Single(s => s.Enabled);
                    source.Validate();
                    Task.Run(() => Worker.RunAsync(source)).GetAwaiter().GetResult();
                    break;
                }
                case ["--alarms", { Length: 1 } code] when code[0] is >= 'A' and <= 'Z':
                {
                    DaReader.Initialize(); // 同上，必须最先做
                    using var parent = ObserveService();
                    using var mutex = new Mutex(true, @$"Global\MicaCollector.Alarms.{code}", out bool owner);
                    if (!owner)
                    {
                        Log("service", $"{code} 已有故障消息子进程，拒绝重复启动");
                        return 3;
                    }
                    var source = Config.Load(code[0]).Single(s => s is { Enabled: true, Alarms: true, Protocol: "da" });
                    source.Validate();
                    using var stop = new CancellationTokenSource();
                    // 服务停止时关掉这根管道，留时间退订、存完手上的消息。
                    if (parent != null)
                        Task.Factory.StartNew(() => { Console.OpenStandardInput().ReadByte(); stop.Cancel(); }, TaskCreationOptions.LongRunning);
                    Task.Run(() => Worker.AlarmsAsync(source, stop.Token)).GetAwaiter().GetResult();
                    break;
                }
                case ["--relay"]:
                {
                    using var parent = ObserveService();
                    using var mutex = new Mutex(true, @"Global\MicaCollector.Relay", out bool owner);
                    if (!owner)
                    {
                        Log("service", "已有转发子进程，拒绝重复启动");
                        return 3;
                    }
                    Task.Run(() => Worker.RelayAsync(Config.CheckedRelay())).GetAwaiter().GetResult();
                    break;
                }
                // CI 用：确认发布的就是这种位数，结构布局和 COM 初始化都正常。
                case ["--selftest", var bits]:
                    if (bits != (IntPtr.Size * 8).ToString()) return 4;
                    DaReader.Initialize();
                    break;
                default: return 2;
            }
            return 0;
        }
        catch (Exception ex)
        {
            if (args.Length == 0) MessageBox.Show(ex.Message, "启动失败");
            else Log("service", string.Join(' ', args) + " 启动失败 " + ex.Message);
            return 1;
        }
    }
}

internal static class Worker
{
    [DllImport("winmm.dll")] static extern uint timeBeginPeriod(uint ms);
    [DllImport("winmm.dll")] static extern uint timeEndPeriod(uint ms);

    public static async Task RelayAsync(RelaySettings settings)
    {
        using var output = new UdpOutput(settings.Target, settings.TargetPort);
        var relay = new Relay(settings, output.Send, m => Program.Log("relay", m));
        Program.Log("relay", "转发子进程已启动");
        var running = relay.RunAsync(CancellationToken.None);
        while (!running.IsCompleted)
        {
            try { Settings.AtomicJson(Program.RelayStatusPath, relay.Status()); }
            catch (Exception ex) { Program.Log("relay", "状态更新失败 " + ex.Message); }
            await Task.WhenAny(running, Task.Delay(2000));
        }
        await running;
    }

    /// <summary>故障消息单独一个进程：它卡住或崩溃，数值照常采集</summary>
    public static async Task AlarmsAsync(Source s, CancellationToken stop)
    {
        string name = s.Code + ".alarms";
        void Log(string message) => Program.Log(name, message);
        using var output = new UdpOutput(s.Target, s.Port);
        // 不带点表，发送速度按最低档。
        var sender = new Delivery(s with { Tags = [] }, output.Send, Log, null, Program.ReadAlarms(s.Code)?.Session ?? 0);
        var loop = new AlarmLoop(() => new AeReader(s.Address, s.AlarmProgId), sender.Post, Program.AlarmStore(s.Code), status =>
        {
            try { Settings.AtomicJson(Program.AlarmStatusPath(s.Code), status with { SendFailures = sender.Failures, Session = sender.Session }); }
            catch (Exception e) when (e is IOException or UnauthorizedAccessException) { Log("状态更新失败 " + e.Message); }
        }, Log);
        Log("故障消息子进程已启动");
        var sending = sender.RunAsync(CancellationToken.None);
        var reading = Task.Factory.StartNew(() => loop.Run(stop), TaskCreationOptions.LongRunning);
        await await Task.WhenAny(sending, reading);
        // 服务最多等 5 秒，留 3 秒把最后几条发出去。
        sender.Hurry();
        for (int i = 0; i < 60 && !sender.Drained; i++) await Task.Delay(50);
        await Task.Delay(100);
        Log("故障消息子进程已停止");
    }

    public static async Task RunAsync(Source s)
    {
        string name = s.Code.ToString();
        string lastError = "";
        void Error(string message)
        {
            Volatile.Write(ref lastError, message);
            Program.Log(name, message);
        }
        using var output = new UdpOutput(s.Target, s.Port);
        var sender = new Delivery(s, output.Send, Error);
        using var archive = new Archive(Program.Store(s.Code), s.ArchiveDays, s.ArchiveBytes);
        var publisher = new SamplePublisher(s, Path.Combine(Settings.Root, $"{name}.kinds.json"), archive, sender, Error);
        var progress = new Progress("connecting", "", DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(), 0);

        var supervisor = new Supervisor(s, () => Program.Reader(s), publisher.Sample, p =>
        {
            if (p.Error != "" && p.Error != Volatile.Read(ref progress).Error) Error(p.Error);
            Volatile.Write(ref progress, p);
        });
        // Windows 默认计时分辨率可能不足以平滑发送几千点每秒的四份数据。
        bool adjusted = timeBeginPeriod(1) == 0;
        using var stop = new CancellationTokenSource();
        try
        {
            Program.Log(name, "采集子进程已启动");
            var sending = sender.RunAsync(stop.Token);
            publisher.Pulse(progress, true);
            var collecting = Task.Run(() => supervisor.RunAsync(stop.Token));
            int tick = 0;
            while (true)
            {
                if (collecting.IsCompleted) { await collecting; return; }
                if (sending.IsCompleted) { await sending; return; }
                var p = Volatile.Read(ref progress);
                if (tick > 0) publisher.Pulse(p, tick % 6 == 0);
                tick++;
                // 进度时间只能由采集循环更新。即使本循环还能响应，也不能掩盖 DCOM 卡死。
                try
                {
                    Settings.AtomicJson(Program.Status(s.Code), new WorkerStatus(Environment.ProcessId,
                        p, s.Tags.Length, sender.Failures, archive.Oldest, Volatile.Read(ref lastError)));
                }
                catch (Exception ex) { Error("状态更新失败 " + ex.Message); }
                await Task.Delay(5000);
            }
        }
        finally
        {
            stop.Cancel();
            if (adjusted) timeEndPeriod(1);
        }
    }
}

internal sealed class CollectorService : ServiceBase
{
    readonly CancellationTokenSource stop = new();
    readonly List<Task> tasks = [];

    public CollectorService()
    {
        ServiceName = Program.ServiceName;
        CanShutdown = true;
        AutoLog = false;
    }

    protected override void OnStart(string[] args)
    {
        var sources = Program.Config.EnabledCodes();
        bool relay = Program.Config.LoadRelay().Enabled;
        // 上次运行留下的状态会让界面误以为还在转发。
        try { File.Delete(Program.RelayStatusPath); }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { Program.Log("service", "清除旧转发状态失败 " + e.Message); }
        if (sources.Length == 0 && !relay) Program.Log("service", "没有启用的来源，服务空闲。启用后请重启服务。");
        foreach (var code in sources)
            tasks.Add(Task.Run(() => Watch(code.ToString(), ["--worker", code.ToString()], () =>
                Program.ReadStatus(code) is { } s ? (s.Pid, s.Progress.Sequence) : null, stop.Token)));
        foreach (var code in Program.Config.AlarmCodes())
            tasks.Add(Task.Run(() => Watch(code + " 故障消息", ["--alarms", code.ToString()], () =>
                Program.ReadAlarms(code) is { } s ? (s.Pid, s.Sequence) : null, stop.Token)));
        if (relay)
            tasks.Add(Task.Run(() => Watch("转发", ["--relay"], () =>
                Program.ReadRelay() is { } s ? (s.Pid, s.Sequence) : null, stop.Token)));
        Program.Log("service", "服务启动");
    }

    static async Task Watch(string code, string[] arguments, Func<(int Pid, long Sequence)?> progress, CancellationToken token)
    {
        int rapidFailures = 0;
        while (!token.IsCancellationRequested)
        {
            var lifetime = Stopwatch.StartNew();
            try
            {
                var info = new ProcessStartInfo(Environment.ProcessPath!) { UseShellExecute = false, RedirectStandardInput = arguments[0] == "--alarms" };
                using var self = Process.GetCurrentProcess();
                info.Environment["MICA_SERVICE_PID"] = self.Id.ToString();
                info.Environment["MICA_SERVICE_START"] = self.StartTime.ToUniversalTime().Ticks.ToString();
                foreach (var argument in arguments) info.ArgumentList.Add(argument);
                using var child = Process.Start(info)!;
                Program.Log("service", $"{code} 已启动，进程号 {child.Id}");
                var timer = Stopwatch.StartNew();
                var watchdog = new WorkerWatchdog(child.Id);
                try
                {
                    while (!child.HasExited)
                    {
                        await Task.Delay(1000, token);
                        var state = progress();
                        if (watchdog.TimedOut(timer.ElapsedMilliseconds, state?.Pid, state?.Sequence))
                        {
                            Program.Log("service", $"{code} 心跳超过 60 秒未更新，结束并重启");
                            break;
                        }
                    }
                }
                finally
                {
                    if (info.RedirectStandardInput && token.IsCancellationRequested)
                    {
                        child.StandardInput.Close();
                        child.WaitForExit(5000);
                    }
                    if (!child.HasExited) child.Kill();
                    child.WaitForExit(5000);
                }
            }
            catch (OperationCanceledException) when (token.IsCancellationRequested) { break; }
            catch (Exception e) { Program.Log("service", $"{code} 监督异常 {e.Message}"); }
            if (!token.IsCancellationRequested)
            {
                // 只对连续快速退出退避，正常运行或看门狗超时仍在 3 秒后恢复。
                rapidFailures = lifetime.ElapsedMilliseconds < 30000 ? rapidFailures + 1 : 0;
                int delay = WorkerWatchdog.RestartDelay(rapidFailures);
                Program.Log("service", $"{code} 子进程退出，{delay} 秒后重启");
                await Task.Delay(delay * 1000, token);
            }
        }
    }

    protected override void OnStop()
    {
        stop.Cancel();
        try { Task.WhenAll(tasks).WaitAsync(TimeSpan.FromSeconds(12)).GetAwaiter().GetResult(); }
        catch (OperationCanceledException) { }
        Program.Log("service", "服务已停止");
    }
    protected override void OnShutdown() => OnStop();
}
