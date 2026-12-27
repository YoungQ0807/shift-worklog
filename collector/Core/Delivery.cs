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
    readonly Channel<Packet> incoming = Channel.CreateBounded<Packet>(4096);
    readonly Source source;
    readonly Action<byte[]> send;
    readonly Action<string> log;
    readonly Sealer seal;
    readonly ulong session;
    readonly TimeProvider clock;
    ulong sequence;
    long failures;
    bool preferRetry;
    public long Failures => Interlocked.Read(ref failures);

    public Delivery(Source source, Action<byte[]> send, Action<string> log, TimeProvider? clock = null)
    {
        this.source = source;
        this.send = send;
        this.log = log;
        this.clock = clock ?? TimeProvider.System;
        seal = new Sealer(Convert.FromBase64String(source.Key), source.Code);
        session = (ulong)this.clock.GetUtcNow().ToUnixTimeMilliseconds();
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
            if (!incoming.Writer.TryWrite(p)) Failed("发送队列已满");
    }

    void Emit(Packet p, ulong seq, ushort flags)
    {
        try
        {
            send(V4.Encode(p, source.Code, flags, session, seq, clock.GetUtcNow().ToUnixTimeMilliseconds(), seal));
        }
        catch (Exception e) { Failed(e.Message); }
    }

    public bool Step(long elapsedMs)
    {
        var due = queue.TryPeek(out _, out var priority) && priority.Due <= elapsedMs;
        Retry job;
        if ((!due || !preferRetry) && incoming.Reader.TryRead(out var p))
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
        if (job.Packet.Type == 1 && job.Next < source.RepeatSeconds.Length)
        {
            if (queue.Count >= 100_000) Failed("重发队列已满");
            else queue.Enqueue(job with { Next = job.Next + 1 },
                (job.First + source.RepeatSeconds[job.Next] * 1000L, job.Sequence));
        }
        return true;
    }

    public async Task RunAsync(CancellationToken token)
    {
        var start = clock.GetTimestamp();
        while (!token.IsCancellationRequested)
        {
            Step((long)clock.GetElapsedTime(start).TotalMilliseconds);
            await Task.Delay(TimeSpan.FromMilliseconds(5), clock, token);
        }
    }

    // 界面补发使用独立会话和独立限速器，每包至少间隔 25 毫秒。
    public async Task<int> ReplayAsync(IEnumerable<Packet> packets, CancellationToken token)
    {
        // 只用命名对象的生存期互斥，await 后可能换线程，不取得线程所有权。
        using var guard = new Mutex(false, @$"Global\MicaCollector.Replay.{source.Code}", out bool created);
        if (!created) throw new InvalidOperationException($"来源 {source.Code} 正在补发，请等待完成");
        int count = 0;
        foreach (var p in packets)
        {
            token.ThrowIfCancellationRequested();
            if (count > 0) await Task.Delay(TimeSpan.FromMilliseconds(25), clock, token);
            Emit(p, ++sequence, 2);
            count++;
        }
        return count;
    }
}
