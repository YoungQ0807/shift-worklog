using System.Diagnostics;
using System.Net;
using System.Text;

namespace MicaCollector;

public class CollectorTests : IDisposable
{
    readonly DirectoryInfo root = Directory.CreateTempSubdirectory();
    public void Dispose() => root.Delete(true);
    static readonly Source Demo = new()
    {
        Code = 'B', Address = "192.0.2.2", Protocol = "da", Target = "192.0.2.3",
        Key = Convert.ToBase64String(System.Security.Cryptography.RandomNumberGenerator.GetBytes(32)),
        Password = "DEMO_PASSWORD", Enabled = true, Tags = [new("DEMO_A", "量, \"甲\"", "=DEMO_")]
    };
    static byte[] Plain(byte[] raw) => ProtocolTests.Open(raw, Convert.FromBase64String(Demo.Key));
    static readonly Packet[] Table = V4.Table(Demo.Tags);
    static Packet[] Data(long ms) => V4.Data(Table[0].Version, ms, [(1, new Reading(12.5, 192))]).ToArray();

    sealed class TestSecrets : ISecrets
    {
        public string Open(string value) => Encoding.UTF8.GetString(Convert.FromBase64String(value));
        public string Seal(string value) => Convert.ToBase64String(Encoding.UTF8.GetBytes(value));
    }

    [Theory]
    [InlineData("0.0.0.0")]
    [InlineData("224.0.0.1")]
    [InlineData("239.255.255.250")]
    [InlineData("255.255.255.255")]
    [InlineData("::1")]
    [InlineData("127.1")]
    public void RejectNonUnicast(string ip)
    {
        Assert.Throws<ArgumentException>(() => (Demo with { Target = ip }).Validate());
        Assert.Throws<ArgumentException>(() => new UdpOutput(ip, 5100));
    }

    [Fact]
    public void BroadcastDependsOnPrefix()
    {
        var local = IPAddress.Parse("192.0.2.10");
        var target = IPAddress.Parse("192.0.2.255");
        Assert.True(Source.IsBroadcast(target, local, 24));
        Assert.False(Source.IsBroadcast(target, local, 23));
        Assert.True(Source.IsBroadcast(IPAddress.Parse("192.0.2.15"), local, 28));
        Assert.False(Source.IsBroadcast(IPAddress.Parse("192.0.2.11"), local, 31));
        Assert.Equal(new[] { 3, 3, 6, 12, 24, 48, 60, 60 }, Enumerable.Range(0, 8).Select(WorkerWatchdog.RestartDelay));
    }

    [Fact]
    public async Task OneReplayPerSource()
    {
        var sender = new Delivery(Demo, _ => { }, _ => { });
        Task<int>? second = null;
        var first = new Delivery(Demo, _ => second = sender.ReplayAsync(Table, default), _ => { });
        Assert.Equal(1, await first.ReplayAsync(Table, default));
        await Assert.ThrowsAsync<InvalidOperationException>(() => second!);
        Assert.Equal(1, await sender.ReplayAsync(Table, default));
    }

    [Fact]
    public void SettingsCsvAndLimits()
    {
        var path = Path.Combine(root.FullName, "config.json");
        var config = new Settings(path, OperatingSystem.IsWindows() ? new MachineSecrets() : new TestSecrets());
        config.Save([Demo]);
        var raw = File.ReadAllText(path);
        Assert.DoesNotContain(Demo.Password, raw);
        Assert.DoesNotContain(Demo.Key, raw);
        var source = Assert.Single(config.Load());
        Assert.Equal(Demo.Password, source.Password);
        Assert.Equal(Demo.Key, source.Key);
        Assert.Throws<ArgumentException>(() => config.Save([Demo with { PeriodSeconds = 3 }]));
        Assert.Throws<ArgumentException>(() => PointFile.Validate(Enumerable.Range(0, PointFile.MaxPoints + 1).Select(i => new Tag($"DEMO_{i}")).ToArray()));
        Assert.Throws<ArgumentException>(() => PointFile.Validate([new Tag("DEMO_重复"), new Tag("DEMO_重复")]));
        string csv = Path.Combine(root.FullName, "points.csv");
        PointFile.Save(csv, Demo.Tags);
        Assert.Equal(Demo.Tags, PointFile.Load(csv));
        Assert.Contains("'=DEMO_", File.ReadAllText(csv));
    }

    [Fact]
    public void RetrySequenceAndFlags()
    {
        var sent = new List<byte[]>();
        var sender = new Delivery(Demo, b => sent.Add(Plain(b)), _ => { });
        sender.Post(Table.Concat(Data(1000)));
        Assert.True(sender.Step(0));
        Assert.True(sender.Step(5));
        foreach (long due in new[] { 2005L, 60005L, 900005L })
        {
            Assert.False(sender.Step(due - 1));
            Assert.True(sender.Step(due));
        }
        Assert.False(sender.Step(9999999));
        Assert.Equal(new ulong[] { 1, 2, 2, 2, 2 }, sent.Select(b => BitConverter.ToUInt64(b, 16)));
        Assert.Equal(new ushort[] { 0, 0, 1, 1, 1 }, sent.Select(b => BitConverter.ToUInt16(b, 6)));
        Assert.All(sent.Skip(2), b =>
        {
            Assert.Equal(sent[1][40..^16], b[40..^16]);
            Assert.NotEqual(sent[1][^16..], b[^16..]);
        });
    }

    [Fact]
    public async Task RateLimitedReplayWithVersionChangesAndTornTail()
    {
        using var archive = new Archive(root.FullName, 7, 100000);
        archive.Append(1000, Table, Data(1000));
        archive.Append(2000, Table, Data(2000));
        archive.Dispose();
        var path = root.GetFiles("*.mwc").Single().FullName;
        long valid = new FileInfo(path).Length;
        File.AppendAllText(path, "MWC3断电残帧");
        var next = V4.Table([new Tag("DEMO_B")]);
        archive.Append(3000, next, V4.Data(next[0].Version, 3000, [(1, Reading.Bad)]).ToArray());
        // 存档仍在写：Windows 上读者必须允许别人写，否则打不开（和 Archive.OpenRead 一样）
        using (var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
        {
            var magic = new byte[4];
            file.Position = valid;
            file.ReadExactly(magic);
            Assert.Equal("MWC3", Encoding.ASCII.GetString(magic));
        }
        archive.Append(3600000, Table, Data(3600000));
        Assert.Equal(2, root.GetFiles("*.mwc").Length);
        var packets = archive.Replay(2000, 3600000).ToArray();
        Assert.Equal(new byte[] { 2, 1, 2, 1 }, packets.Select(p => p.Type));
        Assert.Equal(Table[0].Version, packets[0].Version);
        Assert.Equal(next[0].Version, packets[3].Version);
        Assert.Equal(2000, BitConverter.ToInt64(packets[1].Body));
        var watch = Stopwatch.StartNew();
        var sent = new List<long>();
        var sender = new Delivery(Demo, b =>
        {
            Assert.Equal(2, BitConverter.ToUInt16(Plain(b), 6));
            sent.Add(watch.ElapsedMilliseconds);
        }, _ => { });
        Assert.Equal(4, await sender.ReplayAsync(packets, default));
        Assert.Equal(0, sender.Failures);
        Assert.Equal(4, sent.Count);
        for (int i = 1; i < sent.Count; i++) Assert.True(sent[i] - sent[i - 1] >= 18);
    }

    [Fact]
    public void ExpiryCapacityAndCorruptFrame()
    {
        const long hour = 3600000;
        using var archive = new Archive(root.FullName, 7, 250);
        archive.Append(1000, Table, Data(1000));
        archive.Append(hour, Table, Data(hour));
        archive.Append(2 * hour, Table, Data(2 * hour));
        Assert.True(root.GetFiles().Sum(f => f.Length) <= 250);
        Assert.True(archive.Oldest >= hour);
        archive.Append(200 * hour, Table, Data(200 * hour));
        Assert.Single(root.GetFiles());
        archive.Dispose();
        var path = root.GetFiles().Single().FullName;
        byte corrupted = (byte)(File.ReadAllBytes(path)[9] ^ 255);
        using (var file = File.OpenWrite(path))
        {
            file.Position = 9;
            file.WriteByte(corrupted);
        }
        archive.Append(200 * hour + 1000, Table, Data(200 * hour + 1000));
        Assert.Equal(2, archive.Replay(0, 201 * hour).Count());
    }

    [Fact]
    public void StaleOrMissingProgressTriggersOnlyTheAffectedWorker()
    {
        var a = new WorkerWatchdog(10);
        var b = new WorkerWatchdog(20);
        Assert.False(a.TimedOut(1000, 10, 7));
        Assert.False(a.TimedOut(61000, 10, 7));
        Assert.False(b.TimedOut(59000, 20, 9));
        Assert.True(a.TimedOut(61001, 10, 7));
        Assert.False(b.TimedOut(61001, 20, 10));
        Assert.True(new WorkerWatchdog(30).TimedOut(60001, 10, 20));
        Assert.True(new WorkerWatchdog(40).TimedOut(60001, null, null));
    }

    [Fact]
    public async Task SmoothFirstSendAndBoundedQueue()
    {
        var times = new List<long>();
        var timer = Stopwatch.StartNew();
        using var stop = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        var sender = new Delivery(Demo, _ =>
        {
            times.Add(timer.ElapsedMilliseconds);
            if (times.Count == 12) stop.Cancel();
        }, _ => { });
        sender.Post(Enumerable.Repeat(Table[0], 5000));
        Assert.Equal(904, sender.Failures);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => sender.RunAsync(stop.Token));
        Assert.Equal(12, times.Count);
        Assert.True(times[^1] - times[0] >= 40);
    }

    static Tag[] Many(int n) => Enumerable.Range(1, n).Select(i => new Tag($"DEMO_AREA_{i:0000}", "量", "m³")).ToArray();

    [Fact]
    public void PaceFollowsPointCount()
    {
        var source = Demo with { Tags = Many(PointFile.MaxPoints), PeriodSeconds = 1 };
        source.Validate();
        Assert.InRange(Delivery.Pace(source).Rate, 546, 600);
        Assert.Equal((200, 1), Delivery.Pace(source with { Tags = Many(1000) }));
        Assert.Equal((200, 5), Delivery.Pace(source with { PeriodSeconds = 5 }));
        // 文字太多时整份点表会堵住实时数据；1000 点以内不受影响
        Tag[] Wide(int n) => Many(n).Select(t => t with { Alias = new string('A', 600) }).ToArray();
        PointFile.Validate(Wide(1000));
        Assert.Throws<ArgumentException>(() => PointFile.Validate(Wide(PointFile.MaxPoints)));
    }

    [Fact]
    public void LargeTableDoesNotHoldBackData()
    {
        var types = new List<byte>();
        var sender = new Delivery(Demo, b => types.Add(Plain(b)[4]), _ => { });
        sender.Post(Enumerable.Repeat(Table[0], 1000));
        sender.Post(Enumerable.Repeat(Data(1000)[0], 55));
        for (int i = 0; i < 110; i++) Assert.True(sender.Step(0));
        Assert.Equal(55, types.Count(t => t == 1));
        while (sender.Step(0)) { }
        Assert.Equal(1000, types.Count(t => t == 2));
    }

    [Fact]
    public async Task MaxPointsEverySecondKeepsUp()
    {
        // 首发加 1 秒后的重发，和 5000 点满负荷同一量级。跑 3 秒，队列不能越积越多。
        var source = Demo with { Tags = Many(PointFile.MaxPoints), PeriodSeconds = 1, RepeatSeconds = [1, 60, 900] };
        int sent = 0;
        var sender = new Delivery(source, _ => sent++, _ => { });
        var table = V4.Table(source.Tags);
        var rows = source.Tags.Select((_, i) => ((ushort)(i + 1), new Reading(1.5, 192))).ToArray();
        using var stop = new CancellationTokenSource();
        var running = sender.RunAsync(stop.Token);
        int expected = table.Length;
        sender.Post(table);
        for (int i = 0; i < 3; i++)
        {
            var data = V4.Data(table[0].Version, i * 1000, rows).ToArray();
            Assert.Equal(91, data.Length);
            sender.Post(data);
            expected += data.Length * (i < 2 ? 2 : 1);
            await Task.Delay(1000);
        }
        stop.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => running);
        Assert.Equal(0, sender.Failures);
        Assert.InRange(sent, expected, expected + 91);
    }

    [Fact]
    public async Task ReplaySendsLargeSourcesInBatches()
    {
        var watch = Stopwatch.StartNew();
        var sent = new List<long>();
        var sender = new Delivery(Demo with { Tags = Many(3000) }, _ => sent.Add(watch.ElapsedMilliseconds), _ => { });
        Assert.Equal(9, await sender.ReplayAsync(Enumerable.Repeat(Data(1000)[0], 9), default));
        Assert.True(sent[3] - sent[2] >= 18);
        Assert.True(sent[6] - sent[5] >= 18);
    }

    [Fact]
    public async Task ReplaySpeedFollowsArchivedPoints()
    {
        // 存档时 5000 点，现在只剩 1 点：第一轮按现在的点数，之后按存档的点数。
        var rows = Enumerable.Range(1, PointFile.MaxPoints).Select(i => ((ushort)i, new Reading(1.5, 192))).ToArray();
        var packets = V4.Data(1, 1000, rows).Take(1).Concat(V4.Data(1, 2000, rows)).Concat(V4.Data(1, 3000, rows)).ToArray();
        var watch = Stopwatch.StartNew();
        var sent = new List<long>();
        var sender = new Delivery(Demo, _ => sent.Add(watch.ElapsedMilliseconds), _ => { });
        Assert.Equal(183, await sender.ReplayAsync(packets, default));
        Assert.True(sent[91] - sent[1] > 3 * (sent[182] - sent[92]));
    }

    [Fact]
    public async Task WarnWhenARoundTakesLongerThanThePeriod()
    {
        using var stop = new CancellationTokenSource(TimeSpan.FromSeconds(15));
        var errors = new List<string>();
        int round = 0;
        var supervisor = new Supervisor(Demo with { PeriodSeconds = 1 }, () => new FakeReader(false), (_, _) =>
        {
            // 第一轮慢是在登记点，不提示。
            if (++round <= 2) Thread.Sleep(1100);
            if (round == 3) stop.Cancel();
        }, p => { if (p.State == "running") errors.Add(p.Error); });
        await supervisor.RunAsync(stop.Token);
        Assert.Equal(3, errors.Count);
        Assert.Equal("", errors[0]);
        Assert.Equal("", errors[1]);
        Assert.Contains("超过采集周期", errors[2]);
    }

    [Fact]
    public void OldestIsFoundInDamagedFile()
    {
        using (var first = new Archive(root.FullName, 7, 100000))
        {
            first.Append(5000, Table, Data(5000));
            first.Append(3000, Table, Data(3000));
        }
        var path = root.GetFiles().Single().FullName;
        File.WriteAllBytes(path, [.. "残帧"u8, .. File.ReadAllBytes(path)]);
        using var next = new Archive(root.FullName, 7, 100000);
        next.Append(3600000, Table, Data(3600000));
        Assert.Equal(3000, next.Oldest);
    }

    [Fact]
    public void OldestIgnoresFrameWithBadContent()
    {
        using (var first = new Archive(root.FullName, 7, 100000))
        {
            first.Append(3000, Table, Data(3000));
            first.Append(5000, Table, Data(5000));
        }
        var path = root.GetFiles().Single().FullName;
        var raw = File.ReadAllBytes(path);
        raw[12 + BitConverter.ToInt32(raw, 4) - 1] ^= 255; // 第一帧的最后一个字节
        File.WriteAllBytes(path, raw);
        using var next = new Archive(root.FullName, 7, 100000);
        next.Append(3600000, Table, Data(3600000));
        Assert.Equal(5000, next.Oldest);
    }

    sealed class FakeReader(bool broken) : IReader
    {
        public Task ConnectAsync(CancellationToken token) => broken ? throw new IOException("模拟断线") : Task.CompletedTask;
        public Task<List<BrowseItem>> BrowseAsync(string? parent, CancellationToken token) => throw new NotSupportedException();
        public Task<Reading[]> ReadAsync(Tag[] tags, CancellationToken token) => Task.FromResult<Reading[]>([new(1, 192)]);
        public ValueTask DisposeAsync() => ValueTask.CompletedTask;
    }

    [Fact]
    public async Task SendExceptionsDoNotBreakAcquisitionOrReconnect()
    {
        Assert.Equal(new[] { 1, 2, 4, 8, 16, 32, 60, 60, 60 }, Enumerable.Range(0, 9).Select(Supervisor.Backoff));
        using var stop = new CancellationTokenSource(TimeSpan.FromSeconds(12));
        int connections = 0, samples = 0;
        var sender = new Delivery(Demo, _ => throw new IOException("模拟发送失败"), _ => throw new IOException("模拟日志失败"));
        var runSender = sender.RunAsync(stop.Token);
        var supervisor = new Supervisor(Demo, () => new FakeReader(++connections == 1), (ms, values) =>
        {
            Assert.Equal(0, ms % 1000);
            sender.Post(Data(ms));
            if (++samples == 3) stop.Cancel();
        }, _ => { });
        await supervisor.RunAsync(stop.Token);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => runSender);
        Assert.Equal(2, connections);
        Assert.Equal(3, samples);
        Assert.True(sender.Failures >= 2);
    }

    [Fact]
    public void FirstAnnouncementUsesObservedKindsAndSurvivesRestartAndReorder()
    {
        var source = Demo with { Tags = [new("DEMO_BAD"), new("DEMO_SWITCH"), new("DEMO_VALUE")] };
        var sent = new List<byte[]>();
        var errors = new List<string>();
        string path = Path.Combine(root.FullName, "B.kinds.json");
        using var archive = new Archive(root.FullName, 7, 100000);
        var delivery = new Delivery(source, b => sent.Add(Plain(b)), errors.Add);
        var publisher = new SamplePublisher(source, path, archive, delivery, errors.Add);
        var state = new Progress("connecting", "", 0, 0);
        void Drain()
        {
            while (delivery.Step(0)) { }
        }
        publisher.Pulse(state, true);
        publisher.Sample(1000, [Reading.Bad, Reading.Bad, Reading.Bad]);
        Drain();
        Assert.Equal(3, Assert.Single(sent)[4]);
        Assert.Equal(0u, BitConverter.ToUInt32(sent[0], 32));
        publisher.Sample(2000, [Reading.Bad, new(true, 192), new(10d, 192)]);
        Drain();
        Assert.Equal(new byte[] { 3, 2, 1 }, sent.Select(b => b[4]));
        Assert.Equal(2, BitConverter.ToUInt16(sent[1], 36));
        Assert.Equal(2, BitConverter.ToUInt16(sent[1], 44));
        Assert.Equal(2, sent[1][46]);
        Assert.Equal(2, BitConverter.ToUInt16(sent[2], 48));
        Assert.Equal(BitConverter.ToUInt32(sent[1], 32), BitConverter.ToUInt32(sent[2], 32));
        publisher.Sample(3000, [new(false, 192), Reading.Bad, new(9, 192)]);
        Drain();
        Assert.Equal(3, BitConverter.ToUInt16(sent[3], 36));
        Assert.Equal(2, sent[3][46]);
        Assert.Empty(errors);

        sent.Clear();
        var reordered = source with { Tags = source.Tags.Reverse().ToArray() };
        new SamplePublisher(reordered, path, archive, delivery, errors.Add).Pulse(state, true);
        Drain();
        var expected = V4.Table([new Tag("DEMO_VALUE"), new Tag("DEMO_SWITCH", Kind: 2), new Tag("DEMO_BAD", Kind: 2)]);
        Assert.Equal(expected.Single().Body, sent[0][40..^16]);
        sent.Clear();
        new SamplePublisher(source with { Address = "192.0.2.55" }, path, archive, delivery, errors.Add).Pulse(state, true);
        Drain();
        Assert.Equal(3, Assert.Single(sent)[4]);
        Assert.Empty(errors);
    }

    // 相对定时器每轮推进一次，模拟系统墙钟在等待中突然前跳或回拨。
    sealed class JumpClock(long[] times) : TimeProvider
    {
        int index;
        public override DateTimeOffset GetUtcNow() => DateTimeOffset.FromUnixTimeMilliseconds(times[index]);
        public override ITimer CreateTimer(TimerCallback callback, object? state, TimeSpan due, TimeSpan period)
        {
            if (due > TimeSpan.FromSeconds(1)) throw new InvalidOperationException("回拨后仍在等待旧时间");
            index++;
            return base.CreateTimer(callback, state, TimeSpan.FromMilliseconds(1), period);
        }
    }

    [Fact]
    public async Task ClockJumpsKeepProgressRetryAndArchiveConsistent()
    {
        long[] stamps = [3600000, 3601000, 3601000, 3599000, 7200000, 3600000, 3601000];
        var clock = new JumpClock(stamps);
        using var cancel = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        var messages = new List<byte[]>();
        var errors = new List<string>();
        var delivery = new Delivery(Demo, b => messages.Add(Plain(b)), errors.Add, clock);
        using var archive = new Archive(root.FullName, 7, 100000);
        var publisher = new SamplePublisher(Demo, Path.Combine(root.FullName, "kinds.json"), archive, delivery, errors.Add);
        var watchdog = new WorkerWatchdog(1);
        var progress = new List<Progress>();
        var sampled = new List<long>();
        long elapsed = 0;
        var supervisor = new Supervisor(Demo, () => new FakeReader(false), (stamp, values) =>
        {
            sampled.Add(stamp);
            publisher.Sample(stamp, values);
            while (delivery.Step(elapsed * 1000)) { }
            elapsed++;
            if (sampled.Count == stamps.Length - 1) cancel.Cancel();
        }, p =>
        {
            progress.Add(p);
            publisher.Pulse(p, false);
        }, clock);
        await supervisor.RunAsync(cancel.Token);
        Assert.Empty(errors);
        Assert.Equal(stamps.Skip(1), sampled);
        Assert.Equal(stamps, progress.Select(p => p.Updated));
        for (int i = 0; i < progress.Count; i++)
            Assert.False(watchdog.TimedOut(i * 40000, 1, progress[i].Sequence));
        Assert.Equal(stamps.Length, messages.Count(b => b[4] == 3));
        var data = messages.Where(b => b[4] == 1).ToArray();
        var originals = data.Where(b => b[6] == 0).ToArray();
        Assert.Equal(sampled.Distinct(), originals.Select(b => BitConverter.ToInt64(b, 40)));
        var retry = data.First(b => b[6] == 1);
        Assert.Equal(BitConverter.ToUInt64(originals[0], 16), BitConverter.ToUInt64(retry, 16));
        Assert.Equal(3599000, BitConverter.ToInt64(retry, 24));
        Assert.Equal(3599000, archive.Oldest);
        archive.Dispose();
        var history = archive.Replay(0, 7300000).Where(p => p.Type == 1).Select(p => BitConverter.ToInt64(p.Body));
        Assert.Equal(sampled.Distinct().Order(), history.Order());
    }

    [Fact]
    public void OldestSampleSurvivesSameHourRollbackAndRestart()
    {
        using (var first = new Archive(root.FullName, 7, 100000))
        {
            first.Append(55000, Table, Data(55000));
            first.Append(3000, Table, Data(3000));
            Assert.Equal(3000, first.Oldest);
        }
        using var next = new Archive(root.FullName, 7, 100000);
        next.Append(3600000, Table, Data(3600000));
        Assert.Equal(3000, next.Oldest);
    }

    [Fact]
    public void PreviousConfigLoadsWithoutMigrationOrTypeCache()
    {
        var path = Path.Combine(root.FullName, "config.json");
        var secrets = new TestSecrets();
        var key = secrets.Seal(Demo.Key);
        var password = secrets.Seal(Demo.Password);
        var pin = new string('A', 64);
        // 固定旧版文件布局，不能用新版 Save 生成测试输入。
        File.WriteAllText(path, $$"""
            [{"Code":"A","Enabled":true,"Protocol":"ua","Address":"opc.tcp://192.0.2.20:4862",
              "SecurityMode":"SignAndEncrypt","Policy":"Basic256Sha256","TrustedSha256":"{{pin}}",
              "User":"DEMO_User","PasswordEncrypted":"{{password}}","Target":"192.0.2.3","Port":5100,
              "KeyEncrypted":"{{key}}","PeriodSeconds":5,"RepeatSeconds":[2,60,900],
              "ArchiveDays":7,"ArchiveBytes":17179869184,
              "Tags":[{"ItemID":"ns=2;s=DEMO_A","Alias":"开关","Unit":"","Kind":2}]}]
            """);
        var settings = new Settings(path, secrets);
        Assert.Equal(['A'], settings.EnabledCodes());
        var loaded = Assert.Single(settings.Load());
        loaded.Validate();
        Assert.Equal(Demo.Key, loaded.Key);
        Assert.Equal(Demo.Password, loaded.Password);
        Assert.Equal(2, Assert.Single(loaded.Tags).Kind);
        Assert.Equal(5, loaded.PeriodSeconds);
        settings.Save([loaded]);
        var again = Assert.Single(settings.Load());
        Assert.Equal(loaded.Tags, again.Tags);
        Assert.Equal(pin, again.TrustedSha256);
        Assert.Equal(Demo.Password, again.Password);
    }
}
