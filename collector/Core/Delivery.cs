using System.Net;
using System.Net.Sockets;
using System.Threading.Channels;

namespace MicaCollector;

public sealed class UdpOutput(string ip, int port) : IDisposable
{
    readonly IPEndPoint destination = new(Source.Destination(ip), port);
    Socket? socket;

    public void Send(byte[] packet)
    {
        socket ??= new Socket(destination.AddressFamily, SocketType.Dgram, ProtocolType.Udp) { SendTimeout = 500, EnableBroadcast = false };
        socket.SendTo(packet, destination);
    }
    public void Dispose() => socket?.Dispose();
}

// 调度只由一个消费者推进，序号在首发时分配。使用单调时钟，休眠后不追赶积欠的速率。
public sealed class Delivery
{
    record Retry(Packet Packet, ulong Sequence, long First, int Next);
    readonly PriorityQueue<Retry, (long Due, ulong Sequence)> queue = new();
    // 点表单独排队，和实时数据、心跳交替发。点多时点表有几百包，排在前面会让报警判定迟到。
    readonly Channel<Packet> incoming = Channel.CreateBounded<Packet>(16384);
    readonly Channel<Packet> tables;
    readonly Source source;
    readonly Action<byte[]> send;
    readonly Action<string> log;
    readonly Sealer seal;
    readonly ulong session;
    public ulong Session => session;
    readonly double rate;
    readonly int replayBatch;
    readonly TimeProvider clock;
    ulong sequence;
    long failures;
    bool preferRetry, preferData;
    volatile bool hurry;
    public long Failures => Interlocked.Read(ref failures);

    public Delivery(Source source, Action<byte[]> send, Action<string> log, TimeProvider? clock = null, ulong after = 0)
    {
        this.source = source;
        this.send = send;
        this.log = log;
        this.clock = clock ?? TimeProvider.System;
        seal = new Sealer(Convert.FromBase64String(source.Key), source.Code);
        // after = 上次的会话号：本机时钟往回调过，新会话也要比旧的大，否则接收端当成旧消息。
        session = Math.Max((ulong)this.clock.GetUtcNow().ToUnixTimeMilliseconds(), after + 1);
        (rate, replayBatch) = Pace(source);
        // 开头几轮陆续识别出新类型时，会连着排进几份点表。
        tables = Channel.CreateBounded<Packet>(4096 + 2 * Math.Max(0, source.Tags.Length - 1000));
    }

    /// <summary>
    /// 正常发送每秒最多几个包，补发每 25 毫秒几个包。按点表和重发次数算出需要的量，再留一半余量。
    /// 1000 点以内仍是每秒 200 包。补发约为实时的两倍。
    /// </summary>
    internal static (double Rate, int Replay) Pace(Source source)
    {
        double data = Math.Ceiling(source.Tags.Length / (double)V4.MaxValues) * (1 + source.RepeatSeconds.Length) / source.PeriodSeconds;
        double table = V4.Table(source.Tags).Length / 30.0; // 点表每 30 秒一遍
        return (Math.Max(200, (data + table) * 1.5), Math.Max(1, (source.Tags.Length + 999) / 1000));
    }

    void Failed(string message)
    {
        long count = Interlocked.Increment(ref failures);
        if (count == 1 || count % 100 == 0)
            try { log($"发送失败累计 {count} 次，{message}"); } catch { }
    }

    public void Post(IEnumerable<Packet> packets)
    {
        foreach (var p in packets)
            if (!(p.Type == 2 ? tables : incoming).Writer.TryWrite(p)) Failed("发送队列已满");
    }

    /// <summary>要退出了：先发没发过的，每秒 1000 包，低于转发端的限速</summary>
    public void Hurry() => hurry = true;

    /// <summary>还没首发的包都发完了没有</summary>
    public bool Drained => incoming.Reader.Count + tables.Reader.Count == 0;

    void Emit(Packet p, ulong seq, ushort flags)
    {
        try
        {
            send(V4.Encode(p, source.Code, flags, session, seq, clock.GetUtcNow().ToUnixTimeMilliseconds(), seal));
        }
        catch (Exception e) { Failed(e.Message); }
    }

    bool TryNext(out Packet packet)
    {
        var (first, second) = preferData ? (incoming, tables) : (tables, incoming);
        if (!first.Reader.TryRead(out packet!) && !second.Reader.TryRead(out packet!)) return false;
        preferData = packet.Type == 2;
        return true;
    }

    public bool Step(long elapsedMs)
    {
        var due = queue.TryPeek(out _, out var priority) && priority.Due <= elapsedMs;
        Retry job;
        if ((!due || !preferRetry || hurry) && TryNext(out var p))
        {
            job = new Retry(p, ++sequence, elapsedMs, 0);
            preferRetry = true;
        }
        else if (due)
        {
            job = queue.Dequeue();
            preferRetry = false;
        }
        else return false;

        Emit(job.Packet, job.Sequence, (ushort)(job.Next == 0 ? 0 : 1));
        if (job.Packet.Type is 1 or 4 && job.Next < source.RepeatSeconds.Length)
        {
            if (queue.Count >= 350_000) Failed("重发队列已满");
            else queue.Enqueue(job with { Next = job.Next + 1 },
                (job.First + source.RepeatSeconds[job.Next] * 1000L, job.Sequence));
        }
        return true;
    }

    public async Task RunAsync(CancellationToken token)
    {
        long start = clock.GetTimestamp(), last = start;
        double credit = 1;
        while (!token.IsCancellationRequested)
        {
            // 按实际经过的时间算能发几个，计时器精度变差也不减速。最多攒 50 毫秒，休眠后不追赶。
            long now = clock.GetTimestamp();
            double rate = hurry ? Math.Max(1000, this.rate) : this.rate;
            credit = Math.Min(credit + clock.GetElapsedTime(last, now).TotalSeconds * rate, Math.Max(1, rate * 0.05));
            last = now;
            while (credit >= 1 && !token.IsCancellationRequested && Step((long)clock.GetElapsedTime(start).TotalMilliseconds)) credit--;
            await Task.Delay(TimeSpan.FromMilliseconds(5), clock, token);
        }
    }

    // 界面补发使用独立会话和独立限速器，每批至少间隔 25 毫秒。
    public async Task<int> ReplayAsync(IEnumerable<Packet> packets, CancellationToken token)
    {
        // 只用命名对象的生存期互斥，await 后可能换线程，不取得线程所有权。
        using var guard = new Mutex(false, @$"Global\MicaCollector.Replay.{source.Code}", out bool created);
        if (!created) throw new InvalidOperationException($"来源 {source.Code} 正在补发，请等待完成");
        int count = 0, batch = replayBatch, round = 0;
        long stamp = 0;
        foreach (var p in packets)
        {
            token.ThrowIfCancellationRequested();
            // 存档时的点数可能比现在多，按每一轮实际有几个数据包定速度。
            if (p.Type == 1)
            {
                long sample = BitConverter.ToInt64(p.Body);
                if (sample != stamp)
                {
                    batch = Math.Max(replayBatch, (round + 18) / 19);
                    (stamp, round) = (sample, 0);
                }
                round++;
            }
            if (count > 0 && count % batch == 0) await Task.Delay(TimeSpan.FromMilliseconds(25), clock, token);
            Emit(p, ++sequence, 2);
            count++;
        }
        return count;
    }
}
