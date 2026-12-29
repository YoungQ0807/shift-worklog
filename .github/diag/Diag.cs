using System.Diagnostics;
using System.Net.NetworkInformation;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using MicaCollector;
static class P
{
    [DllImport("ole32.dll")]
    static extern int CoInitializeSecurity(IntPtr sd, int c, IntPtr s, IntPtr r, int level, int imp, IntPtr l, int caps, IntPtr r2);
    static Process? parent; static Mutex? mutex;
    static void Step(string s)
    {
        switch (s)
        {
            case "none": break;
            case "folder": _ = Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData); break;
            case "parent":
                parent = Process.GetProcessById(int.Parse(Environment.GetEnvironmentVariable("DIAG_PID")!));
                parent.Exited += (_, _) => { }; parent.EnableRaisingEvents = true; _ = parent.HasExited; _ = parent.StartTime; break;
            case "mutex": mutex = new Mutex(true, @"Global\DEMO_Diag_" + Environment.ProcessId, out _); break;
            case "dpapi": var m = new MachineSecrets(); _ = m.Open(m.Seal("DEMO")); break;
            case "load": _ = Program.Config.Load('A').Single(); break;
            case "validate": Program.Config.Load('A').Single().Validate(); break;
            case "nics": _ = NetworkInterface.GetAllNetworkInterfaces(); break;
            case "nicprops": foreach (var a in NetworkInterface.GetAllNetworkInterfaces()) _ = a.GetIPProperties().UnicastAddresses.Count; break;
            case "wait": Task.Run(() => Thread.Sleep(200)).GetAwaiter().GetResult(); break;
        }
    }
    static int Main(string[] a)
    {
        if (a[0] == "save")
        {
            ServiceSetup.PrepareDirectory();
            Program.Config.Save([new Source { Code = 'A', Enabled = true, Protocol = "da", Address = "localhost",
                Tags = [new("DEMO_TAG", Kind: 2)], Target = "127.0.0.1",
                Key = Convert.ToBase64String(RandomNumberGenerator.GetBytes(32)) }]);
            return 0;
        }
        if (a[0] == "install") { ServiceSetup.Install("", "", a[1]); ServiceSetup.Control("启动", a[1]); return 0; }
        var t = new Thread(() =>
        {
            string note = "";
            try { foreach (var s in a[1].Split('+')) Step(s); } catch (Exception e) { note = " STEP-ERR " + e.Message; }
            int hr = CoInitializeSecurity(0, -1, 0, 0, 5, 3, 0, 0, 0);
            Console.WriteLine($"{a[0]} {a[1],-30} hr=0x{hr:X8}{note}");
        });
        t.SetApartmentState(a[0] == "sta" ? ApartmentState.STA : ApartmentState.MTA);
        t.Start(); t.Join();
        return 0;
    }
}
