using Microsoft.Win32;
using System.Runtime.InteropServices;
using IEnumString = System.Runtime.InteropServices.ComTypes.IEnumString;

namespace MicaCollector;

// 只声明实际需要的 COM 方法及其前面的虚表占位。同步接口只使用 Read。
[ComImport, Guid("13486D50-4821-11D2-A494-3CB306C10000"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IServerList
{
    [PreserveSig] int EnumClasses(int implemented, [In, MarshalAs(UnmanagedType.LPArray)] Guid[] categories,
        int required, [In, MarshalAs(UnmanagedType.LPArray)] Guid[] needs, out IEnumGuid classes);
    [PreserveSig] int Details(ref Guid id, out IntPtr prog, out IntPtr name);
    [PreserveSig] int Resolve([MarshalAs(UnmanagedType.LPWStr)] string prog, out Guid id);
}

[ComImport, Guid("0002E000-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IEnumGuid
{
    [PreserveSig] int Next(int count, out Guid id, out int fetched);
}

[ComImport, Guid("39C13A4D-011E-11D0-9675-0020AFD8ADB3"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IDaServer
{
    [PreserveSig] int AddGroup([MarshalAs(UnmanagedType.LPWStr)] string name, int active, int rate,
        int client, IntPtr bias, IntPtr deadband, int locale, out int handle, out int revised,
        ref Guid iid, [MarshalAs(UnmanagedType.IUnknown)] out object group);
    void Skip1();
    void Skip2();
    void Skip3();
    [PreserveSig] int RemoveGroup(int handle, int force);
}

[ComImport, Guid("39C13A4F-011E-11D0-9675-0020AFD8ADB3"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IDaBrowser
{
    void Skip1();
    void Skip2();
    [PreserveSig] int Browse(int type, [MarshalAs(UnmanagedType.LPWStr)] string filter, short vt, int access,
        out IEnumString entries);
}

[StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
struct Definition
{
    [MarshalAs(UnmanagedType.LPWStr)] public string Path;
    [MarshalAs(UnmanagedType.LPWStr)] public string Id;
    public int Active, Client, Size;
    public IntPtr Blob;
    public ushort Type, Reserved;
}

[ComImport, Guid("39C13A54-011E-11D0-9675-0020AFD8ADB3"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IDaItems
{
    [PreserveSig] int AddItems(int count,
        [In, MarshalAs(UnmanagedType.LPArray, SizeParamIndex = 0)] Definition[] items,
        out IntPtr result, out IntPtr errors);
}

[ComImport, Guid("39C13A52-011E-11D0-9675-0020AFD8ADB3"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IDaSync
{
    [PreserveSig] int Read(int source, int count,
        [In, MarshalAs(UnmanagedType.LPArray, SizeParamIndex = 1)] int[] handles,
        out IntPtr states, out IntPtr errors);
}

internal sealed class DaReader(Source source) : IReader
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct Host
    {
        public int Zero;
        [MarshalAs(UnmanagedType.LPWStr)] public string Name;
        public IntPtr Auth;
        public int Reserved;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct Query { public IntPtr Iid, Ptr; public int Hr; }

    [DllImport("ole32.dll")]
    static extern int CoCreateInstanceEx(ref Guid cls, IntPtr outer, int context, ref Host host, int count, ref Query query);
    [DllImport("ole32.dll")]
    static extern int CoInitializeSecurity(IntPtr sd, int count, IntPtr svc, IntPtr reserved, int level,
        int imp, IntPtr list, int caps, IntPtr reserved2);
    [DllImport("oleaut32.dll")]
    static extern int VariantClear(IntPtr variant);

    object? server, group;
    int groupHandle;
    readonly Dictionary<int, int> handles = [];
    long nextAdd;

    public static void Initialize()
    {
        DaLayout.Assert();
        AeLayout.Assert();
        if (Marshal.SizeOf<Definition>() != (Environment.Is64BitProcess ? 48 : 28)) throw new InvalidOperationException("OPCITEMDEF 布局错误");
        // 包完整性和模拟级别，必须在本进程首次激活 COM 对象前设置。
        Check(CoInitializeSecurity(0, -1, 0, 0, 5, 3, 0, 0, 0));
    }

    static Exception Explain(Exception e)
    {
        var message = (uint)e.HResult switch
        {
            0x80040155 or 0x80004002 => Environment.Is64BitProcess
                ? "OPC 接口未注册或不可用，请安装并注册 OPC Core Components x64（64 位代理），并确认服务器支持 OPC DA 2.0。操作员站上请改用 32 位版采集程序"
                : "OPC 接口未注册或不可用，本机缺少 32 位 OPC 组件，请确认这台电脑装有 WinCC，并确认服务器支持 OPC DA 2.0",
            0x80070005 => "访问被拒绝，请核对服务运行账户及 DCOM 启动、激活和访问权限",
            0x800706BA => "RPC 不可达，请核对名称解析、网络及 DCOM 策略",
            0x80040154 => "类未注册，请检查 ProgID 及 OPCEnum",
            _ => null
        };
        return message == null ? e : new InvalidOperationException($"0x{e.HResult:X8} {message}", e);
    }

    static void Check(int hr)
    {
        if (hr < 0) throw Explain(Marshal.GetExceptionForHR(hr, -1)!);
    }

    internal static void Release(object? o)
    {
        if (o != null && Marshal.IsComObject(o)) Marshal.FinalReleaseComObject(o);
    }

    internal static object Remote(string address, Guid cls, Guid iid)
    {
        var host = new Host { Name = address };
        var q = new Query { Iid = Marshal.AllocCoTaskMem(16) };
        try
        {
            Marshal.StructureToPtr(iid, q.Iid, false);
            Check(CoCreateInstanceEx(ref cls, 0, 16, ref host, 1, ref q));
            Check(q.Hr);
            return Marshal.GetObjectForIUnknown(q.Ptr);
        }
        finally
        {
            if (q.Ptr != 0) Marshal.Release(q.Ptr);
            Marshal.FreeCoTaskMem(q.Iid);
        }
    }

    static object ServerList(string address) =>
        Remote(address, new Guid("13486D51-4821-11D2-A494-3CB306C10000"), typeof(IServerList).GUID);

    internal static Guid Resolve(string address, string progId)
    {
        foreach (var view in new[] { RegistryView.Registry64, RegistryView.Registry32 })
        {
            using var root = RegistryKey.OpenBaseKey(RegistryHive.ClassesRoot, view);
            using var key = root.OpenSubKey(progId + @"\CLSID");
            if (Guid.TryParse(key?.GetValue("") as string, out var id)) return id;
        }
        object list = ServerList(address);
        try
        {
            Check(((IServerList)list).Resolve(progId, out var id));
            return id;
        }
        finally { Release(list); }
    }

    /// <summary>某一类 OPC 服务器的 ProgID，通过远端 OPCEnum 查</summary>
    internal static List<string> ServersOf(string address, Guid category)
    {
        object list = ServerList(address);
        IEnumGuid? classes = null;
        try
        {
            var names = new List<string>();
            int failed = 0;
            Check(((IServerList)list).EnumClasses(1, [category], 0, [Guid.Empty], out classes));
            while (classes != null && names.Count < 100)
            {
                int hr = classes.Next(1, out var id, out int fetched);
                Check(hr);
                if (fetched != 1) break;
                if (((IServerList)list).Details(ref id, out var prog, out var name) is < 0 and var bad)
                {
                    failed = bad;
                    continue;
                }
                if (prog != 0) names.Add(Marshal.PtrToStringUni(prog)!);
                Marshal.FreeCoTaskMem(prog);
                Marshal.FreeCoTaskMem(name);
            }
            if (names.Count == 0) Check(failed); // 有服务器，但名称都读不到
            return names;
        }
        finally { Release(classes); Release(list); }
    }

    public Task ConnectAsync(CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        try
        {
            server = Remote(source.Address, Resolve(source.Address, source.ProgId), typeof(IDaServer).GUID);
            var iid = typeof(IDaItems).GUID;
            Check(((IDaServer)server).AddGroup("Mica_" + Guid.NewGuid().ToString("N"), 1, source.PeriodSeconds * 1000,
                1, 0, 0, 0, out groupHandle, out _, ref iid, out group));
            _ = (IDaSync)group;
            return Task.CompletedTask;
        }
        catch (Exception e) { throw Explain(e); }
    }

    public Task<List<BrowseItem>> BrowseAsync(string? parent, CancellationToken token)
    {
        IEnumString? entries = null;
        IntPtr count = Marshal.AllocCoTaskMem(4);
        try
        {
            Check(((IDaBrowser)server!).Browse(3, "", 0, 0, out entries));
            var names = new HashSet<string>();
            string[] buffer = new string[128];
            while (entries != null)
            {
                token.ThrowIfCancellationRequested();
                Marshal.WriteInt32(count, 0);
                int hr = entries.Next(buffer.Length, buffer, count);
                Check(hr);
                int n = Marshal.ReadInt32(count);
                if (n < 0 || n > buffer.Length) throw new InvalidDataException("浏览结果无效");
                for (int i = 0; i < n; i++)
                    if (!string.IsNullOrWhiteSpace(buffer[i])) names.Add(buffer[i]);
                if (hr == 1 || n == 0) break;
            }
            return Task.FromResult(names.Select(n => new BrowseItem(n, n, true)).ToList());
        }
        catch (Exception e) { throw Explain(e); }
        finally { Marshal.FreeCoTaskMem(count); Release(entries); }
    }

    void Add(Tag[] tags, int[] rows)
    {
        var defs = rows.Select(i => new Definition
            { Path = "", Id = tags[i].ItemID, Active = 1, Client = i + 1 }).ToArray();
        IntPtr results = 0, errors = 0;
        try
        {
            Check(((IDaItems)group!).AddItems(rows.Length, defs, out results, out errors));
            if (results == 0 || errors == 0) throw new InvalidDataException("OPC 注册结果为空");
            for (int i = 0; i < rows.Length; i++)
            {
                if (Marshal.ReadInt32(errors, i * 4) < 0) continue;
                var item = Marshal.PtrToStructure<ItemResult>(results + i * Marshal.SizeOf<ItemResult>());
                Marshal.FreeCoTaskMem(item.Blob);
                handles[rows[i]] = item.Handle;
            }
        }
        finally { Marshal.FreeCoTaskMem(results); Marshal.FreeCoTaskMem(errors); }
    }

    void ReadBlock(int[] rows, Reading[] values)
    {
        IntPtr states = 0, errors = 0;
        try
        {
            // OPC_DS_CACHE，首次注册后缓存未就绪时保留坏质量。
            Check(((IDaSync)group!).Read(1, rows.Length, rows.Select(i => handles[i]).ToArray(), out states, out errors));
            if (states == 0 || errors == 0) throw new InvalidDataException("OPC 读取结果为空");
            for (int i = 0; i < rows.Length; i++)
            {
                int hr = Marshal.ReadInt32(errors, i * 4);
                if (hr < 0)
                {
                    if ((uint)hr == 0xC0040001) handles.Remove(rows[i]);
                    continue;
                }
                IntPtr state = states + i * Marshal.SizeOf<ItemState>();
                IntPtr variant = state + 16;
                try
                {
                    long time = Marshal.ReadInt64(state, 4);
                    values[rows[i]] = new Reading(Marshal.GetObjectForNativeVariant(variant),
                        (ushort)Marshal.ReadInt16(state, 12),
                        time > 0 ? new DateTimeOffset(DateTime.FromFileTimeUtc(time)).ToUnixTimeMilliseconds() : null);
                }
                catch (Exception) { values[rows[i]] = Reading.Bad; }
                finally { VariantClear(variant); }
            }
        }
        finally { Marshal.FreeCoTaskMem(states); Marshal.FreeCoTaskMem(errors); }
    }

    public Task<Reading[]> ReadAsync(Tag[] tags, CancellationToken token)
    {
        try
        {
            var values = Enumerable.Repeat(Reading.Bad, tags.Length).ToArray();
            if (Environment.TickCount64 >= nextAdd)
            {
                foreach (var rows in Enumerable.Range(0, tags.Length).Where(i => !handles.ContainsKey(i)).Chunk(100))
                {
                    token.ThrowIfCancellationRequested();
                    Add(tags, rows);
                }
                nextAdd = Environment.TickCount64 + 30000;
            }
            // 从服务器缓存读，一次多读些，点多时少跑几十趟网络。
            foreach (var rows in handles.Keys.ToArray().Chunk(500))
            {
                token.ThrowIfCancellationRequested();
                ReadBlock(rows, values);
            }
            return Task.FromResult(values);
        }
        catch (Exception e) { throw Explain(e); }
    }

    public ValueTask DisposeAsync()
    {
        try
        {
            if (group != null)
            {
                Release(group);
                ((IDaServer)server!).RemoveGroup(groupHandle, 1);
            }
        }
        finally { Release(server); }
        return ValueTask.CompletedTask;
    }
}
