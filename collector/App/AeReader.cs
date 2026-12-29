using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;

namespace MicaCollector;

// 只声明用到的方法和它们前面的虚表占位。确认、启用、停用报警的方法在后面，故意不声明。
[ComImport, Guid("65168851-5783-11D1-84A0-00608CB8A7E9"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAeServer
{
    [PreserveSig] int GetStatus(out IntPtr status);
    [PreserveSig] int CreateEventSubscription(int active, int bufferMs, int maxSize, int client, ref Guid iid,
        [MarshalAs(UnmanagedType.IUnknown)] out object subscription, out int revisedMs, out int revisedSize);
    void Skip1();
    [PreserveSig] int QueryEventCategories(int type, out int count, out IntPtr ids, out IntPtr names);
    void Skip2();
    void Skip3();
    void Skip4();
    [PreserveSig] int QueryEventAttributes(int category, out int count, out IntPtr ids, out IntPtr names, out IntPtr types);
}

[ComImport, Guid("65168855-5783-11D1-84A0-00608CB8A7E9"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAeSubscription
{
    [PreserveSig] int SetFilter(int type, int categoryCount, [In, MarshalAs(UnmanagedType.LPArray)] int[] categories,
        int lowSeverity, int highSeverity, int areaCount, IntPtr areas, int sourceCount, IntPtr sources);
    void Skip1();
    [PreserveSig] int SelectReturnedAttributes(int category, int count, [In, MarshalAs(UnmanagedType.LPArray)] int[] ids);
    void Skip2();
    [PreserveSig] int Refresh(int cookie);
}

/// <summary>服务器回调的接口。要给 COM 看见，所以是 public</summary>
[ComVisible(true), Guid("6516885F-5783-11D1-84A0-00608CB8A7E9"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IAeSink
{
    [PreserveSig] int OnEvent(int client, int refresh, int last, int count, IntPtr events);
}

[ComVisible(true), ClassInterface(ClassInterfaceType.None)]
public sealed class AeSink : IAeSink
{
    readonly Action<RawAlarm[], bool, bool> forward;
    readonly IReadOnlyDictionary<int, string[]> names;

    internal AeSink(Action<RawAlarm[], bool, bool> forward, IReadOnlyDictionary<int, string[]> names) => (this.forward, this.names) = (forward, names);

    static string Text(IntPtr p) => p == 0 ? "" : Marshal.PtrToStringUni(p) ?? "";
    static long Ms(uint low, uint high)
    {
        long time = (long)high << 32 | low;
        // 1970 年以前、公元 9999 年以后都当没填。
        return time is <= 116444736000000000 or > 2650467743999999999 ? 0 : (time - 116444736000000000) / 10000;
    }

    internal static RawAlarm Parse(IntPtr p, bool refresh, IReadOnlyDictionary<int, string[]> names)
    {
        var e = Marshal.PtrToStructure<NativeEvent>(p);
        var values = new Dictionary<string, string>();
        if (names.TryGetValue(e.Category, out var labels) && e.Attributes != 0)
            for (int i = 0; i < Math.Min(e.AttributeCount, labels.Length); i++)
            {
                try
                {
                    var value = Marshal.GetObjectForNativeVariant(e.Attributes + i * Marshal.SizeOf<NativeVariant>());
                    values[labels[i]] = value is null or Array ? "" : Convert.ToString(value, System.Globalization.CultureInfo.InvariantCulture) ?? "";
                }
                catch (Exception) { /* 某个属性的类型读不了，不影响这条消息 */ }
            }
        return new(Text(e.Source), Text(e.Condition), Text(e.Message), e.Type, e.Category, e.Severity,
            Ms(e.LowTime, e.HighTime), Ms(e.LowActive, e.HighActive), e.ChangeMask, e.NewState, refresh, values);
    }

    // 内存归调用方，这里只读。异常不能抛回服务器。
    public int OnEvent(int client, int refresh, int last, int count, IntPtr events)
    {
        try
        {
            var rows = new RawAlarm[events == 0 ? 0 : count];
            for (int i = 0; i < rows.Length; i++) rows[i] = Parse(events + i * Marshal.SizeOf<NativeEvent>(), refresh != 0, names);
            forward(rows, refresh != 0, last != 0);
        }
        catch (Exception e) { Program.Log("service", "故障消息解析失败 " + e.Message); }
        return 0;
    }
}

/// <summary>OPC A&amp;E 只读订阅。没有确认、启用、停用报警的代码</summary>
internal sealed class AeReader(string address, string progId, int minSeverity = 1) : IAlarmSource
{
    const int Simple = 1, Condition = 4;
    static readonly Guid Category = new("58E13251-AC87-11D1-84D5-00608CB8A7E9");
    object? server, subscription;
    IConnectionPoint? point;
    AeSink? sink;
    int cookie;
    readonly Dictionary<int, int[]> attributes = [];
    public string Vendor { get; private set; } = "";
    public Dictionary<int, (string Name, int Type, string[] Attributes)> Categories { get; } = [];

    static Exception Explain(Exception e)
    {
        string? text = (uint)e.HResult switch
        {
            0x80040155 or 0x80004002 => "OPC A&E 接口未注册或服务器不支持，请安装或修复 OPC Core Components（opc_aeps.dll）",
            0x80040154 => "报警服务器未注册，请核对 ProgID，并确认 WinCC 装了 OPC A&E 服务器和相应授权",
            0x80040200 or 0x80040202 => "报警服务器不接受订阅，本机可能没有允许它回连",
            0x80070005 => "访问被拒绝，请核对服务运行账户，以及 DCOM 启动、激活和访问权限",
            0x800706BA => "RPC 不可达，请核对名称解析、网络和 DCOM 策略",
            _ => null
        };
        return text == null ? e : new InvalidOperationException($"0x{e.HResult:X8} {text}", e);
    }

    static void Check(int hr)
    {
        if (hr < 0) throw Marshal.GetExceptionForHR(hr, -1)!;
    }

    static int[] Ints(IntPtr p, int count)
    {
        var values = new int[p == 0 ? 0 : count];
        if (values.Length > 0) Marshal.Copy(p, values, 0, values.Length);
        Marshal.FreeCoTaskMem(p);
        return values;
    }

    static string[] Strings(IntPtr p, int count)
    {
        var values = new string[p == 0 ? 0 : count];
        for (int i = 0; i < values.Length; i++)
        {
            var text = Marshal.ReadIntPtr(p, i * IntPtr.Size);
            values[i] = text == 0 ? "" : Marshal.PtrToStringUni(text) ?? "";
            Marshal.FreeCoTaskMem(text);
        }
        Marshal.FreeCoTaskMem(p);
        return values;
    }

    /// <summary>WinCC 主机上注册的 OPC A&amp;E 服务器</summary>
    public static List<string> Servers(string address)
    {
        try { return DaReader.ServersOf(address, Category); }
        catch (Exception e) { throw Explain(e); }
    }

    public void Connect(Action<RawAlarm[], bool, bool> onEvents)
    {
        try
        {
            server = DaReader.Remote(address, DaReader.Resolve(address, progId), typeof(IAeServer).GUID);
            var ae = (IAeServer)server;
            Ping();
            foreach (int type in new[] { Simple, Condition })
            {
                int hr = ae.QueryEventCategories(type, out int count, out var ids, out var names);
                if (hr < 0) continue; // 没有这一类事件
                foreach (var (id, name) in Ints(ids, count).Zip(Strings(names, count)))
                {
                    Check(ae.QueryEventAttributes(id, out int n, out var attributeIds, out var labels, out var types));
                    Marshal.FreeCoTaskMem(types);
                    var found = Ints(attributeIds, n);
                    Categories[id] = (name, type, Strings(labels, n));
                    attributes[id] = found;
                }
            }
            if (Categories.Count == 0) throw new InvalidOperationException("报警服务器没有提供任何事件类别");
            var iid = typeof(IAeSubscription).GUID;
            // 接上回调之前来的事件会漏，由随后的 Refresh 补上。
            Check(ae.CreateEventSubscription(1, 500, 500, 1, ref iid, out subscription, out _, out _));
            var mgt = (IAeSubscription)subscription;
            IntPtr none = Marshal.AllocCoTaskMem(IntPtr.Size); // 个数是 0，但代理不接受空指针
            try
            {
                Marshal.WriteIntPtr(none, 0);
                Check(mgt.SetFilter(Simple | Condition, 0, [0], minSeverity, 1000, 0, none, 0, none));
            }
            finally { Marshal.FreeCoTaskMem(none); }
            var returned = new Dictionary<int, string[]>();
            foreach (var (id, info) in Categories)
            {
                // 要不到附加属性时，仍有时间、文字、源和等级。
                bool ok = attributes[id].Length > 0 && mgt.SelectReturnedAttributes(id, attributes[id].Length, attributes[id]) >= 0;
                returned[id] = ok ? info.Attributes : [];
            }
            var sinkId = typeof(IAeSink).GUID;
            ((IConnectionPointContainer)subscription).FindConnectionPoint(ref sinkId, out point);
            if (point == null) throw new InvalidOperationException("报警服务器不支持回传消息");
            sink = new AeSink(onEvents, returned);
            point.Advise(sink, out cookie);
        }
        catch (Exception e) { throw Explain(e); }
    }

    public void Refresh()
    {
        try { Check(((IAeSubscription)subscription!).Refresh(cookie)); }
        catch (Exception e) { throw Explain(e); }
    }

    public void Ping()
    {
        try
        {
            Check(((IAeServer)server!).GetStatus(out var status));
            if (status == 0) return;
            // 三个 FILETIME 24、状态 4、版本四个 WORD 8 = 36，后面按指针对齐是厂商文字。
            int state = Marshal.ReadInt32(status, 24);
            var vendor = Marshal.ReadIntPtr(status, IntPtr.Size == 8 ? 40 : 36);
            Vendor = vendor == 0 ? "" : Marshal.PtrToStringUni(vendor) ?? "";
            Marshal.FreeCoTaskMem(vendor);
            Marshal.FreeCoTaskMem(status);
            if (state == 6) throw new InvalidOperationException("报警服务器报告它和 WinCC 之间的通信中断");
            if (state is 2 or 3 or 4) throw new InvalidOperationException("报警服务器报告自己没有运行（WinCC 可能没有激活）");
        }
        catch (Exception e) { throw Explain(e); }
    }

    public void Dispose()
    {
        try { if (point != null && cookie != 0) point.Unadvise(cookie); }
        catch (Exception) { /* 服务器已经断开 */ }
        finally
        {
            DaReader.Release(point);
            DaReader.Release(subscription);
            DaReader.Release(server);
            GC.KeepAlive(sink);
        }
    }

    /// <summary>“检查报警接口”：连上、取一次当前报警、再听几秒，写成给人看的文字。不保存、不发送</summary>
    public static string Inspect(string address, string progId)
    {
        var text = new StringBuilder($"服务器  {progId}\r\n");
        using var reader = new AeReader(address, progId);
        using var done = new ManualResetEventSlim();
        var rows = new List<RawAlarm>();
        reader.Connect((batch, _, last) =>
        {
            lock (rows) if (rows.Count < 5000) rows.AddRange(batch);
            if (last) done.Set();
        });
        text.AppendLine($"厂商  {reader.Vendor}");
        reader.Refresh();
        bool complete = done.Wait(TimeSpan.FromSeconds(30));
        Thread.Sleep(5000);
        RawAlarm[] seen;
        lock (rows) seen = rows.ToArray();
        text.AppendLine(complete ? $"能收到消息，当前列出 {seen.Count(r => r.Refresh)} 条，之后 5 秒新来 {seen.Count(r => !r.Refresh)} 条"
            : "已连上，但 30 秒内没收到回传。请检查本机防火墙和 DCOM 是否允许 WinCC 服务器回连，以及两边的 Windows 账户");
        text.AppendLine();
        foreach (var (id, info) in reader.Categories)
            text.AppendLine($"类别 {id}  {info.Name}（{(info.Type == Condition ? "条件" : "普通")}）\r\n    属性  {string.Join("、", info.Attributes)}");
        foreach (var r in seen.TakeLast(20))
        {
            text.AppendLine().AppendLine($"{DateTimeOffset.FromUnixTimeMilliseconds(r.TimeMs).LocalDateTime:MM-dd HH:mm:ss.fff}  {r.Message}");
            text.AppendLine($"    源 {r.Source}  条件 {r.Condition}  类别 {r.Category}  等级 {r.Severity}  变化 {r.ChangeMask}  状态 {r.NewState}  出现 {(r.ActiveMs == 0 ? "没填" : DateTimeOffset.FromUnixTimeMilliseconds(r.ActiveMs).LocalDateTime.ToString("MM-dd HH:mm:ss.fff"))}");
            text.AppendLine("    " + string.Join("  ", r.Attributes.Where(a => a.Value != "").Select(a => $"{a.Key}={a.Value}")));
        }
        return text.ToString();
    }
}
