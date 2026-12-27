using System.ComponentModel;

namespace MicaCollector;

internal static class ServiceChecks
{
    public const string MoveProgram = @"请把 MicaCollector.exe 复制到 C:\Program Files\MicaCollector\，从那里以管理员身份运行后再安装。";

    // 传入已展开的绝对路径，按目录边界匹配，避免误拦 UsersData、TempTools 等目录。
    public static bool CanInstall(string executable, DriveType drive, params string?[] excluded)
    {
        string path = executable.Replace('/', '\\');
        if (drive != DriveType.Fixed || path.StartsWith(@"\\", StringComparison.Ordinal)) return false;
        if (path.StartsWith(@"C:\Users\", StringComparison.OrdinalIgnoreCase)) return false;
        return !excluded.Any(dir => !string.IsNullOrWhiteSpace(dir) &&
            path.StartsWith(dir.Replace('/', '\\').TrimEnd('\\') + "\\", StringComparison.OrdinalIgnoreCase));
    }

    public static string? ImageExecutable(string? imagePath)
    {
        string command = imagePath?.Trim() ?? "";
        if (command.StartsWith('"'))
        {
            int end = command.IndexOf('"', 1);
            return end > 1 ? command[1..end] : null;
        }
        int suffix = command.IndexOf(".exe", StringComparison.OrdinalIgnoreCase);
        return suffix > 0 ? command[..(suffix + 4)] : null;
    }

    public static string Error(Exception error)
    {
        for (Exception? e = error; e != null; e = e.InnerException)
        {
            if (e is not Win32Exception win) continue;
            string reason = win.NativeErrorCode switch
            {
                2 or 3 => "服务程序可能已被移动或删除。请恢复原文件，或卸载后重新安装。",
                5 => "服务账户可能无法读取或执行程序，或当前用户没有管理权限。" + MoveProgram,
                1053 => "服务未及时响应，请查看“最近日志”。",
                1060 => "服务还没安装，请先点“安装并设为自动启动”。",
                1069 or 1326 or 1385 => "请核对服务账户和密码。若缺少“作为服务登录”权限，请管理员打开“本地安全策略”→“本地策略”→“用户权限分配”→“作为服务登录”，添加该账户。",
                1072 => "服务已标记为删除，请关闭 Windows“服务”窗口后重试，或重启计算机。",
                1073 => "服务已经安装，请直接点“启动”。",
                1056 => "服务已经在运行。",
                _ => error == win ? win.Message : $"{error.Message}\n{win.Message}"
            };
            return $"{reason}\n错误码 {win.NativeErrorCode}";
        }
        return error.Message;
    }
}
