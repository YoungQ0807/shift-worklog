namespace MicaCollector;

public record BrowseItem(string Id, string Name, bool Variable);

public interface IReader : IAsyncDisposable
{
    Task ConnectAsync(CancellationToken token);
    Task<List<BrowseItem>> BrowseAsync(string? parent, CancellationToken token);
    Task<Reading[]> ReadAsync(Tag[] tags, CancellationToken token);
}

public sealed record Progress(string State, string Error, long Updated, int Good, long Sequence = 0);

public sealed class Supervisor(Source source, Func<IReader> factory, Action<long, Reading[]> sample,
    Action<Progress> update, TimeProvider? time = null)
{
    readonly TimeProvider clock = time ?? TimeProvider.System;
    long Now => clock.GetUtcNow().ToUnixTimeMilliseconds();
    public static int Backoff(int attempt) => Math.Min(60, 1 << Math.Min(6, attempt));

    public async Task RunAsync(CancellationToken token)
    {
        int failures = 0;
        // 进度序号只随采集推进，系统时间用于界面显示。
        long sequence = 0;
        void Report(Progress state) => update(state with { Sequence = ++sequence });
        int period = source.PeriodSeconds * 1000;
        long? slowAt = null;
        while (!token.IsCancellationRequested)
        {
            try
            {
                Report(new("connecting", "", Now, 0));
                await using var reader = factory();
                await reader.ConnectAsync(token);
                long began = 0, previous = 0;
                int rounds = 0;
                while (true)
                {
                    // 下一整周期开始采样。读取变慢时跳过错过的时隙，绝不补造读数。
                    long now = Now;
                    // 计时器略早唤醒时补足余量。时钟回拨时按新时间采样，不追等旧目标。
                    long target = now - now % period + period;
                    do
                    {
                        long before = now;
                        await Task.Delay(TimeSpan.FromMilliseconds(target - now), clock, token);
                        now = Now;
                        if (now <= before) break;
                    } while (now < target);
                    long aligned = now - now % period;
                    // 跳过了采样时刻，而且真的过了这么久（不是系统改了时间）。第一轮要登记全部点，慢是正常的。
                    long starting = clock.GetTimestamp();
                    if (++rounds > 2 && aligned - previous > period &&
                        clock.GetElapsedTime(began, starting).TotalMilliseconds > period * 1.05) slowAt = starting;
                    (began, previous) = (starting, aligned);
                    var values = await reader.ReadAsync(source.Tags, token);
                    failures = 0;
                    int good = values.Count(r => r.Good);
                    // 提示保留一分钟，偶尔慢一轮不会反复写日志。
                    bool slow = slowAt is long at && clock.GetElapsedTime(at) < TimeSpan.FromMinutes(1);
                    Report(new("running", string.Join("；", new[]
                    {
                        good == values.Length ? "" : $"有 {values.Length - good} 个坏点，正在重试",
                        slow ? "采一轮的时间超过采集周期，会漏采，请加大周期或减少点数" : ""
                    }.Where(x => x != "")), Now, good));
                    sample(aligned, values);
                }
            }
            catch (OperationCanceledException) when (token.IsCancellationRequested) { break; }
            catch (Exception ex)
            {
                int delay = Backoff(failures++);
                // 退避期间仍更新进度。卡在 OPC 调用内时进度停止，交给服务回收。
                for (int remaining = delay; remaining > 0 && !token.IsCancellationRequested; remaining -= 5)
                {
                    Report(new("error", ex.Message, Now, 0));
                    await Task.Delay(TimeSpan.FromSeconds(Math.Min(remaining, 5)), clock, token);
                }
            }
        }
    }
}

// 观察同一个子进程的采集进度。文件重复刷新、旧进程的残留状态都不能续期。
public sealed class WorkerWatchdog(int pid)
{
    long lastUpdate, lastChangeMs;
    public static int RestartDelay(int rapidFailures) => Math.Min(60, 3 << Math.Clamp(rapidFailures - 1, 0, 5));
    public bool TimedOut(long elapsedMs, int? reportedPid, long? updated)
    {
        if (reportedPid == pid && updated is long value && value != lastUpdate)
        {
            lastUpdate = value;
            lastChangeMs = elapsedMs;
        }
        return elapsedMs - lastChangeMs > 60000;
    }
}
