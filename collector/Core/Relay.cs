using System.Diagnostics;
using System.Net;
using System.Net.Sockets;

namespace MicaCollector;

public sealed record StationStatus(char Code, string Ip, long Forwarded, long LastMs, long Rejected, string Reason);
public sealed record RelayStatus(int Pid, long Sequence, long Updated, bool Listening, string Error, long SendFailures,
    string UnknownIp, long UnknownMs, StationStatus[] Stations);

/// <summary>
/// 备用方案：操作员站采集，本机把收到的包原样发给 MICA。不解密、不改包、不回包，没有密钥。
/// 只按登记的来源 IP、代号、外层包头和速度放行。来源 IP 可以伪造，但假包到了 MICA 解不开，会被丢掉。
/// </summary>
public sealed class Relay(RelaySettings settings, Action<byte[]> send, Action<string> log, TimeProvider? time = null)
{
    // 外层 32 + 内层包头 40 + 校验 16，见 docs/WINCC_DESIGN.md 第 2 节。
    public const int MinPacket = 88, MaxPacket = 1200;
    // 5000 点每秒 91 个数据包，各发 4 次，加补发 200 包/秒、点表和心跳，约 600 包/秒，最多约 800。留近一倍余量，网络恢复时的突发也放得下。
    public const int Rate = 1500, Burst = 3000;

    sealed class Counter(Station station)
    {
        public readonly Station Station = station;
        public long Forwarded, LastMs, Rejected, Refill;
        public double Tokens = Burst;
        public string Reason = "";
    }

    readonly TimeProvider clock = time ?? TimeProvider.System;
    readonly Counter[] counters = settings.Stations.Select(s => new Counter(s)).ToArray();
    readonly Dictionary<string, long> logged = []; // 键只有固定几种，不会越积越多
    readonly object gate = new();
    long sequence, failures, unknownMs;
    string unknownIp = "", error = "";
    bool listening;

    long Now => clock.GetUtcNow().ToUnixTimeMilliseconds();

    /// <summary>同一类问题一分钟最多写一条日志</summary>
    void LogRarely(string kind, string message)
    {
        long now = clock.GetTimestamp();
        if (logged.TryGetValue(kind, out long last) && clock.GetElapsedTime(last, now) < TimeSpan.FromMinutes(1)) return;
        logged[kind] = now;
        log(message);
    }

    bool Reject(IEnumerable<Counter> stations, string reason)
    {
        foreach (var c in stations)
        {
            c.Rejected++;
            c.Reason = reason;
            LogRarely("reject" + c.Station.Code, $"拒收 {c.Station.Code}（{c.Station.Ip}）的包，{reason}");
        }
        return false;
    }

    /// <summary>检查一个包，合格就原样发出</summary>
    public bool Handle(ReadOnlySpan<byte> packet, string ip)
    {
        byte[] copy;
        lock (gate)
        {
            var peers = counters.Where(c => c.Station.Ip == ip).ToArray();
            if (peers.Length == 0)
            {
                (unknownIp, unknownMs) = (ip, Now);
                LogRarely("unknown", $"收到没有登记的 {ip} 发来的包，已丢弃");
                return false;
            }
            if (packet.Length is < MinPacket or > MaxPacket || !packet.StartsWith("MWC4"u8) || packet[5..8].ContainsAnyExcept((byte)0))
                return Reject(peers, "格式不对，操作员站可能是旧版采集程序");
            char code = (char)packet[4];
            var c = peers.FirstOrDefault(p => p.Station.Code == code);
            if (c == null) return Reject(peers, $"代号不对，发来的是 {(code is >= 'A' and <= 'Z' ? code : '?')}");
            long now = clock.GetTimestamp();
            if (c.Refill != 0) c.Tokens = Math.Min(Burst, c.Tokens + clock.GetElapsedTime(c.Refill, now).TotalSeconds * Rate);
            c.Refill = now;
            if (c.Tokens < 1) return Reject([c], $"发得太快，超过每秒 {Rate} 包");
            c.Tokens--;
            copy = packet.ToArray();
            try
            {
                send(copy);
                c.Forwarded++;
                c.LastMs = Now;
                return true;
            }
            catch (Exception e) when (e is SocketException or ObjectDisposedException)
            {
                failures++;
                LogRarely("send", $"转发到 MICA 失败累计 {failures} 次，{e.Message}");
                return false;
            }
        }
    }

    public RelayStatus Status()
    {
        lock (gate)
            return new(Environment.ProcessId, Interlocked.Read(ref sequence), Now, listening, error, failures, unknownIp, unknownMs,
                counters.Select(c => new StationStatus(c.Station.Code, c.Station.Ip, c.Forwarded, c.LastMs, c.Rejected, c.Reason)).ToArray());
    }

    void State(bool ok, string message) { lock (gate) (listening, error) = (ok, message); }

    /// <summary>网卡没就绪、网线没插时一直重试；30 秒没收到包就重新绑定，网卡掉线再恢复后不会一直收不到</summary>
    public async Task RunAsync(CancellationToken token, int retryMs = 3000, int idleMs = 30000)
    {
        while (!token.IsCancellationRequested)
        {
            Interlocked.Increment(ref sequence);
            try { await Task.Run(() => Listen(token, idleMs), CancellationToken.None); }
            catch (Exception e) when (e is SocketException or ObjectDisposedException)
            {
                string why = e is SocketException { SocketErrorCode: SocketError.AddressNotAvailable }
                    ? $"本机现在没有 {settings.ListenIp} 这个地址，请检查网卡和网线"
                    : e is SocketException { SocketErrorCode: SocketError.AddressAlreadyInUse }
                        ? $"端口 {settings.ListenPort} 已被别的程序占用" : e.Message;
                State(false, why);
                LogRarely("listen", "不能接收，" + why);
                try { await Task.Delay(retryMs, token); } catch (OperationCanceledException) { }
            }
        }
        State(false, "");
    }

    void Listen(CancellationToken token, int idleMs)
    {
        using var socket = new Socket(AddressFamily.InterNetwork, SocketType.Dgram, ProtocolType.Udp)
            { ReceiveBufferSize = 4 << 20, ReceiveTimeout = 500 };
        if (OperatingSystem.IsWindows()) socket.ExclusiveAddressUse = true;
        socket.Bind(new IPEndPoint(IPAddress.Parse(settings.ListenIp), settings.ListenPort));
        State(true, "");
        var buffer = new byte[2048];
        long last = Stopwatch.GetTimestamp();
        while (!token.IsCancellationRequested && Stopwatch.GetElapsedTime(last).TotalMilliseconds < idleMs)
        {
            Interlocked.Increment(ref sequence);
            EndPoint from = new IPEndPoint(IPAddress.Any, 0);
            try
            {
                int n = socket.ReceiveFrom(buffer, ref from);
                last = Stopwatch.GetTimestamp();
                Handle(buffer.AsSpan(0, n), ((IPEndPoint)from).Address.ToString());
            }
            // 超时、过大的包、Windows 把 ICMP 端口不可达报成连接重置，都不影响继续收。
            catch (SocketException e) when (e.SocketErrorCode is SocketError.TimedOut or SocketError.WouldBlock
                or SocketError.MessageSize or SocketError.ConnectionReset or SocketError.NetworkReset) { }
        }
    }
}
