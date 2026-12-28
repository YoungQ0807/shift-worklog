using System.Net;
using System.Net.Sockets;

namespace MicaCollector;

public class RelayTests
{
    const string Listen = "127.0.0.1", StationIp = "127.0.0.2", Mica = "127.0.0.3";
    static readonly RelaySettings Demo = new()
        { Enabled = true, ListenIp = Listen, Target = Mica, Stations = [new('A', StationIp), new('B', StationIp), new('C', "127.0.0.4")] };

    sealed class Clock : TimeProvider
    {
        public long Ticks = 1;
        public override long GetTimestamp() => Ticks;
        public override long TimestampFrequency => 1000;
    }

    static byte[] Sealed(char code = 'A') => new Sealer(new byte[32], code).Seal(new byte[60]);

    [Fact]
    public void ForwardUnchangedAndReject()
    {
        var sent = new List<byte[]>();
        var logs = new List<string>();
        var relay = new Relay(Demo, sent.Add, logs.Add, new Clock());
        var packet = Sealed();
        Assert.True(relay.Handle(packet, StationIp));
        Assert.Equal(packet, sent.Single());
        Assert.False(relay.Handle(packet, "127.0.0.9"));       // 没登记
        Assert.False(relay.Handle(Sealed('C'), StationIp));    // C 登记在另一个 IP
        Assert.False(relay.Handle(packet.AsSpan(0, 87), StationIp));
        Assert.False(relay.Handle(new byte[1201], StationIp));
        foreach (int i in new[] { 0, 3, 5, 7 })
        {
            var bad = packet.ToArray();
            bad[i] ^= 1;
            Assert.False(relay.Handle(bad, StationIp));
        }
        Assert.Single(sent);
        var s = relay.Status();
        Assert.Equal("127.0.0.9", s.UnknownIp);
        Assert.Equal((1L, 7L), (s.Stations[0].Forwarded, s.Stations[0].Rejected));
        Assert.Equal(0, s.Stations[2].Rejected);
        Assert.Equal(3, logs.Count); // 没登记、A、B 各一条，重复的不再写
    }

    [Fact]
    public void LimitEachCode()
    {
        var clock = new Clock();
        int sent = 0;
        var relay = new Relay(Demo, _ => sent++, _ => { }, clock);
        byte[] a = Sealed(), b = Sealed('B');
        for (int i = 0; i < Relay.Burst + 50; i++) relay.Handle(a, StationIp);
        Assert.Equal(Relay.Burst, sent);
        Assert.True(relay.Handle(b, StationIp)); // A 超速不影响 B
        clock.Ticks += 100;
        sent = 0;
        for (int i = 0; i < 200; i++) relay.Handle(a, StationIp);
        Assert.Equal(Relay.Rate / 10, sent);
    }

    [Fact]
    public void SendFailureKeepsGoing()
    {
        bool broken = true;
        var relay = new Relay(Demo, _ => { if (broken) throw new SocketException((int)SocketError.NetworkUnreachable); }, _ => { });
        Assert.False(relay.Handle(Sealed(), StationIp));
        broken = false;
        Assert.True(relay.Handle(Sealed(), StationIp));
        Assert.Equal(1, relay.Status().SendFailures);
    }

    static int FreePort()
    {
        using var s = new Socket(AddressFamily.InterNetwork, SocketType.Dgram, ProtocolType.Udp);
        s.Bind(new IPEndPoint(IPAddress.Loopback, 0));
        return ((IPEndPoint)s.LocalEndPoint!).Port;
    }

    static async Task Until(Func<bool> ready)
    {
        for (int i = 0; i < 100 && !ready(); i++) await Task.Delay(50);
        Assert.True(ready());
    }

    [Fact]
    public async Task RebindAndForwardOverUdp()
    {
        int port = FreePort();
        using var stop = new CancellationTokenSource(TimeSpan.FromSeconds(30)); // 收不到时报失败，不会一直等
        using var mica = new UdpClient(new IPEndPoint(IPAddress.Parse(Mica), 0));
        using var output = new UdpOutput(Mica, ((IPEndPoint)mica.Client.LocalEndPoint!).Port);
        // 先占住端口，确认会一直重试，放开后自动恢复。
        var blocker = new Socket(AddressFamily.InterNetwork, SocketType.Dgram, ProtocolType.Udp) { ExclusiveAddressUse = true };
        blocker.Bind(new IPEndPoint(IPAddress.Parse(Listen), port));
        var relay = new Relay(Demo with { ListenPort = port }, output.Send, _ => { });
        var running = relay.RunAsync(stop.Token, 50, 200);
        await Until(() => relay.Status().Error.Contains("占用"));
        blocker.Dispose();
        await Until(() => relay.Status().Listening);
        await Task.Delay(500); // 已经因为没收到包重新绑定过
        using var station = new UdpClient(new IPEndPoint(IPAddress.Parse(StationIp), 0));
        var packet = Sealed('B');
        var received = mica.ReceiveAsync(stop.Token).AsTask();
        for (int i = 0; i < 20 && !received.IsCompleted; i++)
        {
            await station.SendAsync(new byte[1900], new IPEndPoint(IPAddress.Parse(Listen), port)); // 过大的包不能让它停下
            await station.SendAsync(packet, new IPEndPoint(IPAddress.Parse(Listen), port));
            await Task.WhenAny(received, Task.Delay(100));
        }
        Assert.Equal(packet, (await received).Buffer);
        Assert.Equal(0, station.Available); // 从不回包
        stop.Cancel();
        await running;
        Assert.False(relay.Status().Listening);
    }

    [Fact]
    public async Task MissingAddressIsRetried()
    {
        using var stop = new CancellationTokenSource();
        var relay = new Relay(Demo with { ListenIp = "192.0.2.77" }, _ => { }, _ => { });
        var running = relay.RunAsync(stop.Token, 20);
        await Until(() => relay.Status() is { Sequence: > 3 } s && s.Error.Contains("192.0.2.77"));
        stop.Cancel();
        await running;
    }

    sealed class Plain : ISecrets
    {
        public string Seal(string value) => value;
        public string Open(string value) => value;
    }

    [Fact]
    public void ConfigCompatibilityAndConflict()
    {
        string path = Path.Combine(Directory.CreateTempSubdirectory("DEMO_relay_").FullName, "config.json");
        var config = new Settings(path, new Plain());
        var source = new Source
        {
            Code = 'A', Enabled = true, Address = "opc.tcp://localhost:1", SecurityMode = "None", Tags = [new("DEMO")],
            Target = Mica, Key = Convert.ToBase64String(new byte[32])
        };
        config.Save([source]);
        Assert.StartsWith("[", File.ReadAllText(path)); // 没用转发时旧版也能读
        Assert.False(config.LoadRelay().Enabled);
        var conflict = Assert.Throws<ArgumentException>(() => config.Save([source], Demo));
        Assert.Contains("代号 A", conflict.Message);
        config.Save([source with { Enabled = false }], Demo);
        Assert.Equal(Demo.Stations, config.CheckedRelay().Stations);
        Assert.Empty(config.EnabledCodes());
        config.Save([source with { Enabled = false, Key = "" }], Demo with { Enabled = false });
        Assert.Throws<InvalidOperationException>(() => config.CheckedRelay()); // 停用后不能再被拉起
        config.Save([source with { Enabled = false }], Demo);
        config.Save([source with { Enabled = false }]); // 只存来源不丢转发
        Assert.True(config.LoadRelay().Enabled);
    }

    [Fact]
    public void InvalidSettings()
    {
        foreach (var bad in new[]
        {
            Demo with { ListenIp = "0.0.0.0" }, Demo with { ListenIp = "" }, Demo with { Target = "224.0.0.1" },
            Demo with { Target = Listen }, Demo with { Target = StationIp }, Demo with { Stations = [] },
            Demo with { ListenPort = 0 }, Demo with { Stations = [new('A', StationIp), new('A', "127.0.0.4")] },
            Demo with { Stations = [new('a', StationIp)] }, Demo with { Stations = [new('A', "127.0.0.2; calc")] }
        })
        {
            Assert.Throws<ArgumentException>(() => bad.Validate([]));
            Assert.Throws<ArgumentException>(() => bad.FirewallCommand(@"C:\a.exe"));
        }
        (Demo with { Enabled = false, ListenIp = "" }).Validate([]); // 没启用不检查
    }

    [Fact]
    public void Firewall()
    {
        string s = Demo.FirewallCommand(@"C:\Program Files\Mica's\MicaCollector.exe");
        Assert.Contains("-LocalAddress '127.0.0.1' -LocalPort 5100 -RemoteAddress '127.0.0.2','127.0.0.4'", s);
        Assert.Contains(@"-Program 'C:\Program Files\Mica''s\MicaCollector.exe'", s);
    }
}
