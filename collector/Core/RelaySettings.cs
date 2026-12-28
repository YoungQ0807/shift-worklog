namespace MicaCollector;

public sealed record Station(char Code, string Ip);

public sealed record RelaySettings
{
    public bool Enabled { get; init; }
    public string ListenIp { get; init; } = "";
    public int ListenPort { get; init; } = 5100;
    public string Target { get; init; } = "";
    public int TargetPort { get; init; } = 5100;
    public Station[] Stations { get; init; } = [];

    internal void CheckConflict(Source[] sources)
    {
        if (!Enabled) return;
        foreach (var s in sources)
            if (s.Enabled && Stations.Any(t => t.Code == s.Code))
                throw new ArgumentException($"代号 {s.Code} 已在本机启用采集，不能同时转发");
    }

    void CheckFields()
    {
        Source.Unicast(ListenIp, "本机监听网卡");
        Source.Unicast(Target, "MICA 服务器");
        if (ListenPort is < 1 or > 65535 || TargetPort is < 1 or > 65535)
            throw new ArgumentException("监听和目标端口必须在 1 到 65535 之间");
        if (Target == ListenIp) throw new ArgumentException("MICA IP 不能和监听 IP 相同");
        if (Stations.Length is < 1 or > 4) throw new ArgumentException("请登记 1 到 4 个操作员站代号");
        if (Stations.Any(s => s.Code is < 'A' or > 'Z') || Stations.DistinctBy(s => s.Code).Count() != Stations.Length)
            throw new ArgumentException("操作员站代号必须是 A 到 Z 的单个大写字母，不能重复");
        foreach (var station in Stations)
        {
            Source.Unicast(station.Ip, "操作员站");
            if (station.Ip == Target) throw new ArgumentException("MICA 目标不能是操作员站 IP");
        }
    }

    public void Validate(Source[] sources)
    {
        if (!Enabled) return;
        CheckFields();
        CheckConflict(sources);
        // 网卡可能还没就绪，是否能绑定由转发进程重试。
        Source.Destination(Target);
        Source.Destination(ListenIp, "本机监听网卡");
        foreach (var s in Stations) Source.Destination(s.Ip, "操作员站");
    }

    public string FirewallCommand(string executable)
    {
        CheckFields();
        const string name = "MicaCollector-Relay";
        var ips = string.Join(",", Stations.Select(s => $"'{s.Ip}'").Distinct());
        // PowerShell 也把弯引号当引号，路径中的单引号用两个单引号表示。
        if (string.IsNullOrWhiteSpace(executable) || executable.Any(c => char.IsControl(c) || c is '‘' or '’' or '‚' or '‛'))
            throw new ArgumentException("程序路径含不支持的字符");
        return $"Remove-NetFirewallRule -Name '{name}' -ErrorAction SilentlyContinue\r\n" +
            $"New-NetFirewallRule -Name '{name}' -DisplayName '{name}' -Direction Inbound -Action Allow -Protocol UDP " +
            $"-LocalAddress '{ListenIp}' -LocalPort {ListenPort} -RemoteAddress {ips} -Program '{executable.Replace("'", "''")}'";
    }
}
