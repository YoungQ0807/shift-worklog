using Microsoft.Win32;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Principal;
using System.ServiceProcess;

namespace MicaCollector;

internal static class ServiceSetup
{
    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern IntPtr OpenSCManager(string? machine, string? database, uint access);
    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern IntPtr CreateService(IntPtr manager, string name, string display, uint access, uint type,
        uint start, uint error, string path, string? group, IntPtr tag, string? dependencies, string account, string? password);
    [DllImport("advapi32.dll", SetLastError = true)]
    static extern bool DeleteService(IntPtr service);
    [DllImport("advapi32.dll")]
    static extern bool CloseServiceHandle(IntPtr handle);

    [StructLayout(LayoutKind.Sequential)]
    struct FailureActions
    {
        public uint ResetSeconds;
        public IntPtr RebootMessage, Command;
        public uint Count;
        public IntPtr Actions;
    }

    [DllImport("advapi32.dll", EntryPoint = "ChangeServiceConfig2W", SetLastError = true)]
    static extern bool SetRecovery(IntPtr service, uint level, ref FailureActions actions);
    [DllImport("advapi32.dll", EntryPoint = "ChangeServiceConfig2W", SetLastError = true)]
    static extern bool SetDelayedStart(IntPtr service, uint level, ref int enabled);

    static void ConfigureRecovery(IntPtr service)
    {
        // SC_ACTION 每项为两个 DWORD（动作 1 表示重启，延迟单位为毫秒）。
        // 一天无故障后计数清零，第三次及以后均等待一分钟。
        int[] actions = [1, 5000, 1, 30000, 1, 60000];
        var settings = new FailureActions
        {
            ResetSeconds = 86400, Count = 3, Actions = Marshal.AllocHGlobal(actions.Length * sizeof(int))
        };
        try
        {
            Marshal.Copy(actions, 0, settings.Actions, actions.Length);
            int delayed = 1;
            if (!SetRecovery(service, 2, ref settings) || !SetDelayedStart(service, 3, ref delayed))
                throw new Win32Exception();
        }
        finally { Marshal.FreeHGlobal(settings.Actions); }
    }

    static FileSystemAccessRule Grant(SecurityIdentifier sid, FileSystemRights rights) => new(
        sid, rights, InheritanceFlags.ContainerInherit | InheritanceFlags.ObjectInherit,
        PropagationFlags.None, AccessControlType.Allow);

    public static void PrepareDirectory()
    {
        using var identity = WindowsIdentity.GetCurrent();
        if (!new WindowsPrincipal(identity).IsInRole(WindowsBuiltInRole.Administrator))
            throw new InvalidOperationException("请右键选择“以管理员身份运行”，以管理服务和保护配置目录。");
        var dir = new DirectoryInfo(Settings.Root);
        if (dir.Exists)
        {
            if (dir.Attributes.HasFlag(FileAttributes.ReparsePoint) || !dir.GetAccessControl().AreAccessRulesProtected)
                throw new InvalidOperationException("配置目录权限不安全，请检查目录所有者和继承权限。");
            return;
        }
        var acl = new DirectorySecurity();
        acl.SetAccessRuleProtection(true, false);
        acl.AddAccessRule(Grant(new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid, null), FileSystemRights.FullControl));
        acl.AddAccessRule(Grant(new SecurityIdentifier(WellKnownSidType.LocalSystemSid, null), FileSystemRights.FullControl));
        dir.Create(acl);
    }

    public static void Install(string account, string password, string? executable = null)
    {
        executable = Path.GetFullPath(executable ?? Environment.ProcessPath!);
        var drive = executable.StartsWith(@"\\", StringComparison.Ordinal) ? DriveType.Network : new DriveInfo(executable).DriveType;
        const string profiles = @"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList";
        const string folders = @"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders";
        if (!ServiceChecks.CanInstall(executable, drive,
            Registry.GetValue(profiles, "ProfilesDirectory", null) as string,
            Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),
            Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),
            Registry.GetValue(folders, "{374DE290-123F-4565-9164-39C4925E467B}", null) as string,
            Environment.GetEnvironmentVariable("OneDrive"), Path.GetTempPath(),
            Environment.GetEnvironmentVariable("TEMP"), Environment.GetEnvironmentVariable("TMP"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "Temp"),
            @"C:\Temp"))
            throw new InvalidOperationException(ServiceChecks.MoveProgram);

        bool useDefault = string.IsNullOrWhiteSpace(account);
        if (useDefault) account = @"NT AUTHORITY\NetworkService";
        var sid = useDefault ? new SecurityIdentifier(WellKnownSidType.NetworkServiceSid, null) :
            (SecurityIdentifier)new NTAccount(account.StartsWith(@".\") ? Environment.MachineName + account[1..] : account)
                .Translate(typeof(SecurityIdentifier));
        var manager = OpenSCManager(null, null, 3);
        if (manager == 0) throw new Win32Exception();
        try
        {
            // 直接调用服务管理器，密码不传给命令行，也不写配置文件。
            var service = CreateService(manager, Program.ServiceName, "MICA 只读采集服务", 0x10012, 0x10,
                2, 1, $"\"{executable}\" --service", null, 0, null, account, useDefault ? null : password);
            if (service == 0) throw new Win32Exception();
            try
            {
                ConfigureRecovery(service);
                var dir = new DirectoryInfo(Settings.Root);
                var acl = dir.GetAccessControl();
                acl.AddAccessRule(Grant(sid, FileSystemRights.Modify));
                dir.SetAccessControl(acl);
            }
            catch { DeleteService(service); throw; }
            finally { CloseServiceHandle(service); }
        }
        finally { CloseServiceHandle(manager); }
    }

    const string ServiceKey = @$"HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Services\{Program.ServiceName}";

    static void CheckImagePath(string current)
    {
        string? path = ServiceChecks.ImageExecutable(Registry.GetValue(ServiceKey, "ImagePath", null) as string);
        const string reinstall = "请卸载服务后，从正确的程序目录重新安装。";
        if (path == null || !Path.IsPathFullyQualified(path))
            throw new InvalidOperationException("服务登记的程序路径为空或无效。" + reinstall);
        // File.Exists 会把访问被拒绝也当成文件不存在。
        try
        {
            if (File.GetAttributes(path).HasFlag(FileAttributes.Directory))
                throw new InvalidOperationException($"服务登记的路径指向目录，无法启动程序。\n{path}\n" + reinstall);
        }
        catch (Exception e) when (e is FileNotFoundException or DirectoryNotFoundException)
        {
            throw new InvalidOperationException($"服务登记的程序不存在，可能已被移动或删除。\n{path}\n" +
                $"请恢复原文件，或卸载后重新安装。\n错误码 {e.HResult & 0xffff}", e);
        }
        catch (UnauthorizedAccessException e)
        {
            throw new InvalidOperationException($"没有权限访问服务登记的程序，请检查读取和执行权限。\n{path}\n错误码 5", e);
        }
        if (!Path.GetFullPath(path).Equals(Path.GetFullPath(current), StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException($"服务登记的程序和当前打开的程序不同。\n服务登记：{path}\n当前程序：{current}\n" + reinstall);
    }

    public static void Control(string command, string? executable = null)
    {
        using var service = new ServiceController(Program.ServiceName);
        if (command == "启动")
        {
            // 先查询服务，未安装时保留服务管理器返回的错误码。
            var startType = service.StartType;
            CheckImagePath(executable ?? Environment.ProcessPath!);
            // 旧版本原地升级时，也为既有的自动启动服务应用恢复设置。
            if (startType == ServiceStartMode.Automatic)
            {
                using var handle = service.ServiceHandle;
                ConfigureRecovery(handle.DangerousGetHandle());
            }
            service.Start();
            service.WaitForStatus(ServiceControllerStatus.Running, TimeSpan.FromSeconds(25));
            return;
        }
        if (service.Status != ServiceControllerStatus.Stopped)
        {
            service.Stop();
            service.WaitForStatus(ServiceControllerStatus.Stopped, TimeSpan.FromSeconds(25));
        }
        if (command != "卸载") return;
        string? account = Registry.GetValue(ServiceKey, "ObjectName", null) as string;
        if (!DeleteService(service.ServiceHandle.DangerousGetHandle())) throw new Win32Exception();
        if (string.IsNullOrEmpty(account)) return;
        // 只撤销安装时授予本服务账户的修改权限，保留管理员设置的其他规则。
        try
        {
            var sid = (SecurityIdentifier)new NTAccount(account.StartsWith(@".\") ? Environment.MachineName + account[1..] : account)
                .Translate(typeof(SecurityIdentifier));
            var dir = new DirectoryInfo(Settings.Root);
            var acl = dir.GetAccessControl();
            acl.RemoveAccessRuleSpecific(Grant(sid, FileSystemRights.Modify));
            dir.SetAccessControl(acl);
        }
        catch (IdentityNotMappedException) { Program.Log("service", "账户无法解析，请检查旧账户的目录权限"); }
    }
}
