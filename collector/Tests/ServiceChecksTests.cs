using System.ComponentModel;

namespace MicaCollector;

public class ServiceChecksTests
{
    [Theory]
    [InlineData(@"c:\USERS\其他用户\Downloads", DriveType.Fixed, false)]
    [InlineData(@"C:\Users\甲\OneDrive - 公司\桌面", DriveType.Fixed, false)]
    [InlineData(@"D:\同步\桌面\采集", DriveType.Fixed, false)]
    [InlineData(@"D:\同步\下载", DriveType.Fixed, false)]
    [InlineData(@"D:\temp\解压", DriveType.Fixed, false)]
    [InlineData(@"\\server\share", DriveType.Fixed, false)]
    [InlineData(@"Z:\采集", DriveType.Network, false)]
    [InlineData(@"E:\采集", DriveType.Removable, false)]
    [InlineData(@"C:\Program Files\MicaCollector", DriveType.Fixed, true)]
    [InlineData(@"C:\UsersData", DriveType.Fixed, true)]
    [InlineData(@"D:\TempTools", DriveType.Fixed, true)]
    public void InstallLocation(string folder, DriveType drive, bool allowed) =>
        Assert.Equal(allowed, ServiceChecks.CanInstall(folder + @"\MicaCollector.exe", drive,
            null, "", @"D:\同步\桌面", @"D:\同步\下载", @"D:\Temp\"));

    [Theory]
    [InlineData(" \"C:\\Program Files\\MicaCollector.exe\" --service", @"C:\Program Files\MicaCollector.exe")]
    [InlineData(@"D:\采集\MicaCollector.EXE --service", @"D:\采集\MicaCollector.EXE")]
    [InlineData(null, null)]
    [InlineData("\"未闭合", null)]
    public void ImagePath(string? command, string? expected) =>
        Assert.Equal(expected, ServiceChecks.ImageExecutable(command));

    [Theory]
    [InlineData(2, "移动或删除")]
    [InlineData(3, "移动或删除")]
    [InlineData(5, "服务账户")]
    [InlineData(1053, "最近日志")]
    [InlineData(1060, "安装并设为自动启动")]
    [InlineData(1069, "作为服务登录")]
    [InlineData(1326, "密码")]
    [InlineData(1385, "用户权限分配")]
    [InlineData(1072, "标记为删除")]
    [InlineData(1073, "已经安装")]
    [InlineData(1056, "已经在运行")]
    [InlineData(9999, "原始错误")]
    public void NativeError(int code, string reason)
    {
        var native = new Win32Exception(code, "原始错误");
        var wrapped = new InvalidOperationException("外层", new Exception("内层", native));
        foreach (Exception error in new Exception[] { native, wrapped })
        {
            string message = ServiceChecks.Error(error);
            Assert.Contains(reason, message);
            Assert.Contains($"错误码 {code}", message);
        }
    }

    [Fact]
    public void PreserveMessage() =>
        Assert.Equal("路径不一致", ServiceChecks.Error(new InvalidOperationException("路径不一致")));
}
