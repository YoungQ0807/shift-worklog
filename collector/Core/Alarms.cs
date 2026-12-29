using System.Collections.Concurrent;
using System.Diagnostics;
using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;

namespace MicaCollector;

/// <summary>OPC A&amp;E 的一条原始事件。属性按服务器报的名称存，不写死编号</summary>
public sealed record RawAlarm(string Source, string Condition, string Message, int Type, int Category, int Severity,
    long TimeMs, long ActiveMs, int ChangeMask, int NewState, bool Refresh, IReadOnlyDictionary<string, string> Attributes);

/// <summary>发给 MICA 的一条故障消息，字段见 docs/WINCC_DESIGN.md 4.2</summary>
public sealed record AlarmEvent(string eid, string key, string kind, bool active, bool acked, long at, long since,
    int sev, string text, string src, string cond, string cls, string typ, string area);

public sealed record AlarmStatus(int Pid, long Sequence, long Updated, string State, string Error, int Active,
    long Received, long LastMs, long SendFailures, ulong Session = 0);

public interface IAlarmSource : IDisposable
{
    /// <summary>连接并订阅。之后事件从任意线程来，回调里只排队，不做别的</summary>
    void Connect(Action<RawAlarm[], bool, bool> onEvents);
    /// <summary>要一份当前全部报警。结果也走回调，最后一批带 last</summary>
    void Refresh();
    /// <summary>问一下服务器还在不在，不在就抛异常</summary>
    void Ping();
}

public static class AlarmPacket
{
    static readonly JsonSerializerOptions Json = new() { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };
    public const int KeysPerPacket = 50;

    static string Cut(string s, int max)
    {
        if (s.Length <= max) return s;
        return s[..(char.IsHighSurrogate(s[max - 1]) ? max - 1 : max)];
    }

    /// <summary>去掉控制字符和不成对的代理字符，它们存不进数据库</summary>
    static string Clean(string s)
    {
        var text = new StringBuilder(s.Length);
        foreach (var rune in s.EnumerateRunes())
            text.Append(Rune.IsControl(rune) ? " " : rune.ToString());
        return text.ToString().Trim();
    }

    static AlarmEvent Limit(AlarmEvent e, int text, int other) => e with
    {
        text = Cut(e.text, text), src = Cut(e.src, other), cond = Cut(e.cond, other),
        cls = Cut(e.cls, other), typ = Cut(e.typ, other), area = Cut(e.area, other)
    };

    /// <summary>中文一个字占 3 个字节，超出一包时先缩短次要文字，再缩短正文</summary>
    public static AlarmEvent Fit(AlarmEvent e)
    {
        e = e with { text = Clean(e.text), src = Clean(e.src), cond = Clean(e.cond), cls = Clean(e.cls), typ = Clean(e.typ), area = Clean(e.area) };
        foreach (var (text, other) in new[] { (300, 80), (300, 40), (200, 30), (100, 20), (60, 10) })
        {
            var cut = Limit(e, text, other);
            if (JsonSerializer.SerializeToUtf8Bytes(cut, Json).Length <= V4.MaxBody) return cut;
        }
        return Limit(e, 30, 5);
    }

    public static Packet Event(AlarmEvent e) => new(4, 0, 1, JsonSerializer.SerializeToUtf8Bytes(e, Json));

    static Packet State(string state, string error, int active, int snap, int part, int total, string[] keys) =>
        new(5, 0, 1, JsonSerializer.SerializeToUtf8Bytes(new { state, error = Cut(Clean(error), 120), active, snap, part, total, keys }, Json));

    public static Packet Pulse(string state, string error, int active) => State(state, error, active, 0, 0, 0, []);

    /// <summary>接收端一份快照最多收 512 包</summary>
    public const int MaxSnapshotKeys = 512 * KeysPerPacket;

    public static IEnumerable<Packet> Snapshot(int snap, string[] keys)
    {
        var parts = keys.Length == 0 ? [[]] : keys.Chunk(KeysPerPacket).ToArray();
        return parts.Select((p, i) => State("running", "", keys.Length, snap, i + 1, parts.Length, p));
    }

    public static string Line(AlarmEvent e) => JsonSerializer.Serialize(e, Json);
}

/// <summary>由原始事件推出出现、恢复、确认，并记住当前全部未恢复的报警。只在一个线程里用</summary>
public sealed class AlarmTracker
{
    const int ActiveChanged = 1, AckChanged = 2, SubconditionChanged = 0x20, Active = 2, Acked = 4, MaxTracks = 50_000;

    /// <summary>一个报警对象。恢复后也留着，用来认出迟到的旧状态</summary>
    sealed class Track(string group)
    {
        public readonly string Group = group;
        public string Number = "", Text = "";
        public AlarmEvent? Now;          // 未恢复时：这一次出现，kind = in，acked 随确认变
        public long Last, ActiveMs, Used;
        public long Start;               // 最近一次出现，恢复后也留着
        public long Base;                // 这一轮 Refresh 开始时的 ActiveMs
        public bool Guess;               // 没见过出现，先见到升级：出现时间等 Refresh 说
        public bool Listed, Touched;     // Refresh 期间：列出来了 / 有实时变化
    }

    readonly Dictionary<string, Track> tracks = [];
    readonly Dictionary<string, List<string>> groups = [];
    public List<AlarmEvent> Settled { get; private set; } = [];
    readonly List<RawAlarm> deferred = [];
    bool refreshing, settling, strict; // strict：只认精确的，对不上就当新的
    long used;
    public AlarmEvent[] Current => tracks.Values.Where(t => t.Now != null).Select(t => t.Now!).ToArray();
    public string[] Keys => tracks.Where(t => t.Value.Now != null).Select(t => t.Key).ToArray();
    public int Count { get; private set; }

    static string Hash(params object[] parts) => Convert.ToHexStringLower(
        SHA256.HashData(Encoding.UTF8.GetBytes(string.Join('\n', parts))).AsSpan(0, 8));

    static string Pick(RawAlarm raw, params string[] names)
    {
        foreach (var name in names)
            foreach (var (key, value) in raw.Attributes)
                if (key.Replace(" ", "").Replace("_", "").Equals(name, StringComparison.OrdinalIgnoreCase) && value != "") return value;
        return "";
    }

    static string Number(RawAlarm raw) => Pick(raw, "MSGNR", "MSGNUMBER", "MESSAGENUMBER", "ALARMNUMBER", "ALARMID", "NR");

    /// <summary>
    /// 按规范，一个（源，条件）就是一个报警，文字、出现时间怎么变都是它。
    /// 有确凿证据说明服务器让几条消息共用一个源时才分开：编号不同；一次 Refresh 列了两条；一条没恢复又出现文字不同的一条。
    /// 分开以后按编号、文字、出现时间配对，尽力而为。
    /// </summary>
    /// <returns>null = Refresh 里还对不准，等这一轮收齐、别的都配完再配</returns>
    (string Key, Track Track)? Find(RawAlarm raw, string text)
    {
        string number = Number(raw), group = Hash("group", raw.Source, raw.Condition, raw.Category);
        if (!groups.TryGetValue(group, out var known)) known = [];
        bool Fits(Track t) => raw.ActiveMs == 0 || t.ActiveMs == 0 || t.ActiveMs == raw.ActiveMs;
        bool wait = raw.Refresh && refreshing && !settling && !strict;
        if (known.Count == 1)
        {
            var only = tracks[known[0]];
            bool sameNumber = number != "" && only.Number == number, changed = only.Text != text;
            bool other = number != "" && only.Number != "" && !sameNumber || raw.Refresh && only.Listed ||
                !raw.Refresh && !refreshing && changed && !sameNumber && only.Now != null &&
                    (raw.ChangeMask & ActiveChanged) != 0 && (raw.NewState & Active) != 0;
            if (!other)
            {
                // 内容对不上的先放着，免得占了后面真正对得上的那一条。
                if (wait && !sameNumber && (changed || !Fits(only))) return null;
                if (number != "") only.Number = number;
                return (known[0], only);
            }
        }
        string? key = number == "" ? null : known.Find(k => tracks[k].Number == number && !(raw.Refresh && tracks[k].Listed));
        if (key == null)
        {
            // 一次 Refresh 不会把同一条列两遍：已经列过的，再来一条就是另一个，哪怕内容完全一样。
            var rows = known.Where(k => (number == "" || tracks[k].Number == "") && !(raw.Refresh && tracks[k].Listed)).ToArray();
            var same = rows.Where(k => tracks[k].Text == text).OrderByDescending(k => raw.ActiveMs > 0 && tracks[k].ActiveMs == raw.ActiveMs)
                .ThenByDescending(k => tracks[k].Now != null == ((raw.NewState & Active) != 0 || !raw.Refresh)).ThenByDescending(k => tracks[k].Used).ToArray();
            // Refresh 里文字相同、出现时间不同的，可能是又来了一次，也可能是另一个同名的：收齐再看。
            if (wait && same.Length > 0 && !Fits(tracks[same[0]])) return null;
            key = strict ? same.FirstOrDefault(k => Fits(tracks[k])) : same.FirstOrDefault();
            // 联锁停机时几条故障会同一毫秒出现，所以新出现的只认文字，不能只凭时间当成同一条。
            // 恢复、确认、更新说的是已有的报警：文字里的数值变了，而未恢复的只有一个对得上，就是它。
            bool fresh = !raw.Refresh && (raw.NewState & Active) != 0 && (raw.ChangeMask == 0 || (raw.ChangeMask & ActiveChanged) != 0);
            // Refresh 没收完时，对得上的那一个可能还没列出来，实时消息不能放宽。
            if (key == null && !fresh && !strict && (raw.Refresh || !refreshing))
            {
                var open = rows.Where(k => tracks[k] is { Now: not null } t && !(raw.Refresh && t.Listed) && Fits(t)).ToArray();
                if (open.Length > 0 && wait) return null;
                if (open.Length == 1) key = open[0];
            }
            if (key != null && number != "") tracks[key].Number = number;
        }
        if (key == null)
        {
            if (tracks.Count >= MaxTracks) Prune();
            key = number != "" ? Hash("key", group, number) : known.Count == 0 ? group : Hash("text", group, text); // 文字会变，守规范的不用文字
            while (tracks.ContainsKey(key)) key = Hash("next", key, raw.ActiveMs);
            tracks[key] = new(group) { Number = number };
            if (!groups.TryGetValue(group, out known)) groups[group] = known = [];
            known.Add(key);
        }
        return (key, tracks[key]);
    }

    void Prune()
    {
        foreach (var (key, _) in tracks.Where(t => t.Value.Now == null).OrderBy(t => t.Value.Used).Take(MaxTracks / 2).ToArray()) Remove(key);
    }

    void Remove(string key)
    {
        var known = groups[tracks[key].Group];
        known.Remove(key);
        if (known.Count == 0) groups.Remove(tracks[key].Group);
        tracks.Remove(key);
    }

    void Set(Track track, AlarmEvent? now)
    {
        Count += (now == null ? 0 : 1) - (track.Now == null ? 0 : 1);
        track.Now = now;
    }

    public void BeginRefresh()
    {
        foreach (var track in tracks.Values) (track.Listed, track.Touched, track.Guess, track.Base) = (false, false, false, track.ActiveMs);
        deferred.Clear();
        refreshing = true;
    }

    /// <summary>没收完就断线了。放着没配的先按新的记下，不然断线期间恢复的就漏了</summary>
    public List<AlarmEvent> CancelRefresh()
    {
        var events = new List<AlarmEvent>();
        if (!refreshing) return events;
        strict = true;
        foreach (var raw in deferred)
        {
            // 几条共用一个源、又刚有更新的变化，分不清它是谁的旧状态：不记，重连后的核对会再列。
            if (groups.TryGetValue(Hash("group", raw.Source, raw.Condition, raw.Category), out var known) && known.Count > 1 &&
                known.Any(k => tracks[k].Touched && tracks[k].Last >= raw.TimeMs)) continue;
            events.AddRange(All(raw));
        }
        foreach (var track in tracks.Values.Where(t => t is { Guess: true, Now: not null }))
        {
            track.Guess = false;
            events.Add(track.Now!);
        }
        strict = refreshing = false;
        deferred.Clear();
        return events;
    }

    /// <summary>Refresh 全部收完：没列出来的就是断线期间恢复了的。不补造恢复事件，由快照告诉 MICA</summary>
    /// <returns>期间有没有实时变化。有的话新旧可能交错，应该早点再核对一次</returns>
    public bool EndRefresh() // 收齐后才配上的事件在 Settled
    {
        if (!refreshing) return false;
        // 精确对得上的都配完了，剩下的再放宽。
        settling = true;
        Settled = deferred.SelectMany(All).ToList();
        settling = false;
        deferred.Clear();
        foreach (var track in tracks.Values)
            if (track is { Now: not null, Listed: false, Touched: false }) Set(track, null);
        refreshing = false;
        // 共用一个源的，去掉早已恢复的：万一是误分开的，剩一个就回到按规范处理。
        foreach (var (key, track) in tracks.Where(t => t.Value is { Now: null, Listed: false, Touched: false } && groups[t.Value.Group].Count > 1).ToArray())
            if (groups[track.Group].Count > 1) Remove(key);
        return tracks.Values.Any(t => t.Touched);
    }

    /// <summary>上一条事件之前要先补的「出现」：没见过它出现，先来了确认</summary>
    public AlarmEvent? Before { get; private set; }

    /// <summary>这条消息带来的全部事件，按先后</summary>
    public List<AlarmEvent> All(RawAlarm raw)
    {
        var e = Handle(raw);
        return new[] { Before, e }.OfType<AlarmEvent>().ToList();
    }

    /// <summary>返回要发、要存的事件（前面还可能有 <see cref="Before"/>）。没有新内容的返回 null</summary>
    public AlarmEvent? Handle(RawAlarm raw)
    {
        Before = null;
        AlarmEvent? listed = null;
        if (!raw.Refresh && refreshing)
        {
            // 放着没配的那条正好有了变化（多半是恢复了）：先补记它的出现，不然收齐时它已经没了。
            int i = deferred.FindIndex(d => (d.Source, d.Condition, d.Category, d.Message) == (raw.Source, raw.Condition, raw.Category, raw.Message)
                && (raw.ActiveMs == 0 || d.ActiveMs == 0 || d.ActiveMs == raw.ActiveMs));
            if (i >= 0)
            {
                var first = deferred[i];
                deferred.RemoveAt(i);
                strict = true;
                listed = Handle(first) ?? Before;
                strict = false;
            }
        }
        Before = listed;
        // 服务器可能不理会过滤：操作跟踪事件带操作员姓名，不收。
        if (raw.Type is not (1 or 4)) return null;
        string text = string.IsNullOrWhiteSpace(raw.Message) ? Pick(raw, "TEXT01", "TEXT1") : raw.Message;
        AlarmEvent Make(string eid, string key, string kind, bool active, bool acked, long at, long since) => AlarmPacket.Fit(new(
            eid, key, kind, active, acked, at, since, Math.Clamp(raw.Severity, 1, 1000), text, raw.Source, raw.Condition,
            Pick(raw, "CLASSNAME", "CLASS"), Pick(raw, "TYPENAME", "TYPE"), Pick(raw, "AREANAME", "AREA")));

        if (raw.Type == 1)
            return Make(Hash("event", raw.Source, raw.Category, text, Number(raw), raw.TimeMs), "", "event", false, false, raw.TimeMs, 0);

        string plain = AlarmPacket.Fit(new("", "", "", false, false, 0, 0, 1, text, "", "", "", "", "")).text;
        if (Find(raw, plain) is not var (key, track))
        {
            deferred.Add(raw);
            return null;
        }
        bool active = (raw.NewState & Active) != 0, acked = (raw.NewState & Acked) != 0;
        bool activeChanged = !raw.Refresh && (raw.ChangeMask & ActiveChanged) != 0, ackChanged = !raw.Refresh && (raw.ChangeMask & AckChanged) != 0;
        bool escalated = !raw.Refresh && !activeChanged && (raw.ChangeMask & SubconditionChanged) != 0; // 新出现时两个标志可能一起来，那是出现
        if (refreshing)
        {
            // Refresh 的旧状态可能排在实时变化后面到，不能把刚恢复的又翻回来。
            if (raw.Refresh && track.Touched && raw.TimeMs <= track.Last)
            {
                // 状态不要，但它可能带来一次没见过的出现（断线期间换过一次，重连后紧接着又升级或恢复）。
                // 这一轮开始前的出现时间更新、又不是正在跟的那一次，就是没见过的。
                if (raw.ActiveMs == 0 || !(track.Guess && active) && (raw.ActiveMs <= track.Base || raw.ActiveMs == track.Start)) return null;
                bool same = active && track.Now != null && (track.Guess || raw.ActiveMs > track.Start); // 现在未恢复的就是这一次
                var seen = Make(Hash("in", key, raw.ActiveMs), key, "in", same, same && track.Now!.acked, raw.ActiveMs, raw.ActiveMs);
                if (same)
                {
                    seen = seen with { text = track.Now!.text, sev = track.Now.sev };
                    track.Guess = false;
                    track.Start = raw.ActiveMs;
                    Set(track, seen);
                }
                return seen;
            }
            if (raw.Refresh) track.Listed = true; else track.Touched = true;
        }
        track.Text = plain;
        var old = track.Now;
        track.Last = raw.TimeMs;
        track.Used = ++used;

        if (!active)
        {
            long begun = raw.ActiveMs == 0 || raw.ActiveMs == track.ActiveMs ? track.Start : raw.ActiveMs;
            if (track.Guess) Before ??= old;
            track.Guess = false;
            Set(track, null);
            // 没见过它出现就恢复了（刚连上时常有）：恢复消息里带着出现时间，补记一条。
            // 和上次见过的出现时间比，不和这一条的开头比：高限升到高高限也会改出现时间，那不是新的一条。
            bool missed = raw.ActiveMs > 0 && (activeChanged ? old == null || raw.ActiveMs > track.ActiveMs && track.ActiveMs > 0
                : raw.Refresh && raw.ActiveMs > track.ActiveMs); // 断线期间出现又恢复、还没确认的，Refresh 会列出来
            if (raw.ActiveMs > 0) track.ActiveMs = raw.ActiveMs;
            if (missed) track.Start = raw.ActiveMs;
            if (missed)
                Before ??= Make(Hash("in", key, raw.ActiveMs), key, "in", !raw.Refresh, false, raw.ActiveMs, raw.ActiveMs); // Refresh 列的后面没有恢复消息，直接记成已恢复
            if (activeChanged || old != null && !ackChanged && !raw.Refresh) // 有的服务器不填变化标志
                return Make(Hash("out", key, raw.TimeMs), key, "out", false, acked, raw.TimeMs, missed ? raw.ActiveMs : old?.since ?? raw.ActiveMs);
            return ackChanged && acked ? Make(Hash("ack", key, raw.TimeMs), key, "ack", false, true, raw.TimeMs, begun) : null;
        }

        // 同一次出现沿用第一次的时间和编号：确认、文字或等级变化不能变成新的一条。
        long start = raw.ActiveMs > 0 ? raw.ActiveMs : raw.TimeMs;
        bool again = old == null || activeChanged && start != old.at ||
            // 出现时间变新了，又不是高限升到高高限这类变化：中间恢复过一次，没收到。
            raw.ActiveMs > track.ActiveMs && track.ActiveMs > 0 && !escalated;
        if (raw.ActiveMs > 0) track.ActiveMs = raw.ActiveMs;
        long since = !again ? old!.since : raw.ActiveMs > 0 || activeChanged ? start : 0;
        var now = Make(again ? Hash("in", key, start) : old!.eid, key, "in", true, acked, again ? start : old!.at, since);
        Set(track, now);
        track.Start = now.at;
        if (old == null && refreshing && escalated)
        {
            track.Guess = true;
            return null;
        }
        if (ackChanged && acked && !activeChanged && again) Before = now;
        if (ackChanged && acked && !activeChanged) return Make(Hash("ack", key, raw.TimeMs), key, "ack", true, true, raw.TimeMs, since);
        return again || now != old ? now : null;
    }
}

/// <summary>故障消息的本机存档，一天一个文件，一行一条，供手动补发。重连后重复列出的不再写</summary>
public sealed class AlarmLog(string directory, int days = 30, long maxFile = 64 << 20)
{
    const int MaxSeen = 200_000;
    HashSet<string> seen = [], older = []; // 两代，满了丢掉旧的一代
    bool loaded;

    string PathOf(long ms) => Path.Combine(directory, Day(ms) + ".jsonl");
    static string Day(long ms) => DateTimeOffset.FromUnixTimeMilliseconds(ms).ToString("yyyyMMdd", CultureInfo.InvariantCulture);
    IEnumerable<FileInfo> Files() => Directory.Exists(directory)
        ? new DirectoryInfo(directory).EnumerateFiles("????????.jsonl").OrderBy(f => f.Name, StringComparer.Ordinal) : [];

    static IEnumerable<AlarmEvent> Read(string path)
    {
        using var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        using var reader = new StreamReader(file, new UTF8Encoding(false));
        while (reader.ReadLine() is { } line)
        {
            AlarmEvent? e = null;
            try { e = JsonSerializer.Deserialize<AlarmEvent>(line); } catch (JsonException) { /* 断电时没写完的一行 */ }
            if (e is { eid.Length: 16, text: not null, src: not null }) yield return e;
        }
    }

    // 按收到的日期分文件：很久以前出现、现在才列出来的报警，也写在今天的文件里。
    public void Append(IEnumerable<AlarmEvent> events, long now)
    {
        Directory.CreateDirectory(directory);
        if (!loaded)
        {
            foreach (var file in Files().TakeLast(3)) foreach (var e in Read(file.FullName)) Remember(e.eid);
            loaded = true;
        }
        var fresh = events.Where(e => !Saved(e.eid)).DistinctBy(e => e.eid).ToArray();
        if (fresh.Length == 0) return;
        string path = PathOf(now);
        if (!File.Exists(path))
        {
            string cutoff = Day(now - days * 86400000L) + ".jsonl";
            foreach (var old in Files().Where(f => string.CompareOrdinal(f.Name, cutoff) < 0).ToArray()) old.Delete();
        }
        else if (new FileInfo(path).Length > maxFile) throw new IOException("今天的故障消息存档已满，新消息只发送、不存档");
        // 前面先换行：上次断电留下的半行不会和新的一行连在一起。
        using var writer = new FileStream(path, FileMode.Append, FileAccess.Write, FileShare.Read);
        writer.Write(Encoding.UTF8.GetBytes((writer.Position > 0 ? "\n" : "") + string.Join('\n', fresh.Select(AlarmPacket.Line))));
        writer.Flush(true);
        foreach (var e in fresh) Remember(e.eid); // 写成功才记，写失败的下次再试
    }

    public bool Saved(string eid) => seen.Contains(eid) || older.Contains(eid);

    void Remember(string eid)
    {
        if (seen.Count >= MaxSeen) (older, seen) = (seen, []);
        seen.Add(eid);
    }

    /// <summary>左闭右开，按事件时间挑</summary>
    public IEnumerable<Packet> Replay(long start, long end) =>
        Files().SelectMany(f => Read(f.FullName)).Where(e => e.at >= start && e.at < end).Select(AlarmPacket.Event);
}

/// <summary>连接、重连、定时快照。所有判断都在这一个循环里，COM 回调只负责排队</summary>
public sealed class AlarmLoop(Func<IAlarmSource> factory, Action<IEnumerable<Packet>> post, AlarmLog store,
    Action<AlarmStatus> report, Action<string> log, TimeProvider? time = null)
{
    public const int PulseMs = 10_000, SnapshotMs = 60_000, RefreshMs = 300_000, RecheckMs = 60_000, RefreshWaitMs = 60_000;
    readonly record struct Batch(RawAlarm[] Rows, bool Refresh, bool Last);
    readonly TimeProvider clock = time ?? TimeProvider.System;
    readonly AlarmTracker tracker = new();
    int snap;
    long sequence, received, lastMs;
    string state = "connecting", error = "";
    long Now => clock.GetUtcNow().ToUnixTimeMilliseconds();

    void Report() => report(new(Environment.ProcessId, ++sequence, Now, state, error, tracker.Count, received, lastMs, 0));

    void Pulse()
    {
        post([AlarmPacket.Pulse(state, error, tracker.Count)]);
        if (unsaved.Count > 0) Store([]);
        Report();
    }

    void Snapshot()
    {
        // 截断的快照会让 MICA 把没列出的当成已恢复，所以宁可不发。
        if (tracker.Count > AlarmPacket.MaxSnapshotKeys) error = $"未恢复的报警超过 {AlarmPacket.MaxSnapshotKeys} 条，无法核对，请先在 WinCC 里处理";
        else
        {
            error = "";
            post(AlarmPacket.Snapshot(++snap, tracker.Keys));
        }
    }

    void Process(Batch batch)
    {
        var events = new List<AlarmEvent>();
        foreach (var raw in batch.Rows) events.AddRange(tracker.All(raw));
        Send(events);
    }

    void Send(List<AlarmEvent> events)
    {
        if (events.Count == 0) return;
        received += events.Count;
        lastMs = Now;
        post(events.Select(AlarmPacket.Event));
        Store(events);
    }

    readonly List<AlarmEvent> unsaved = [];
    readonly HashSet<string> waiting = [];
    /// <summary>写失败的留着，每次报状态时再试，最多留一万条</summary>
    void Store(IEnumerable<AlarmEvent> events)
    {
        unsaved.AddRange(events.Where(e => !store.Saved(e.eid) && waiting.Add(e.eid)));
        try
        {
            store.Append(unsaved, Now);
            unsaved.Clear();
            waiting.Clear();
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        {
            if (unsaved.Count > 10_000)
            {
                foreach (var old in unsaved.Take(unsaved.Count - 10_000)) waiting.Remove(old.eid);
                unsaved.RemoveRange(0, unsaved.Count - 10_000);
            }
            Fail("故障消息存档失败 " + e.Message);
        }
    }

    readonly Dictionary<string, long> logged = [];
    void Fail(string message)
    {
        if (logged.TryGetValue(message, out long at) && clock.GetElapsedTime(at) < TimeSpan.FromMinutes(10)) return;
        if (logged.Count > 100) logged.Clear();
        logged[message] = clock.GetTimestamp();
        log(message);
    }

    public void Run(CancellationToken token)
    {
        int failures = 0;
        while (!token.IsCancellationRequested)
        {
            var queue = new BlockingCollection<Batch>(100_000);
            bool overflow = false;
            IAlarmSource? source = null;
            try
            {
                (state, error) = ("connecting", "");
                Pulse();
                source = factory();
                source.Connect((rows, refresh, last) => { if (!queue.TryAdd(new(rows, refresh, last))) Volatile.Write(ref overflow, true); });
                token.ThrowIfCancellationRequested();
                Listen(source, queue, () => Volatile.Read(ref overflow), () => failures = 0, token);
            }
            catch (OperationCanceledException) when (token.IsCancellationRequested) { }
            catch (Exception e)
            {
                (state, error) = ("error", e.Message);
                Fail("故障消息读取失败 " + e.Message);
            }
            Send(tracker.CancelRefresh());
            // 已经收到、还没处理的实时消息不能丢；没收完的 Refresh 作废。断开可能卡住，所以断开前先处理一遍。
            void Drain() { while (queue.TryTake(out var rest)) if (!rest.Refresh) Process(rest); }
            Drain();
            try { source?.Dispose(); } catch (Exception e) { Fail("断开报警服务器失败 " + e.Message); }
            Drain();
            for (int left = Supervisor.Backoff(failures++); left > 0 && !token.IsCancellationRequested; left -= 5)
            {
                Pulse();
                token.WaitHandle.WaitOne(TimeSpan.FromSeconds(Math.Min(left, 5)));
            }
        }
    }

    void Listen(IAlarmSource source, BlockingCollection<Batch> queue, Func<bool> overflow, Action healthy, CancellationToken token)
    {
        // 计时都从连上开始算；refreshed 之前当前列表不完整，不能发快照，也不算“接收中”。
        long start = clock.GetTimestamp(), pulse = 0, snapshot = 0, refreshAt = 0;
        long? waiting = null;
        bool refreshed = false;
        long Elapsed() => (long)clock.GetElapsedTime(start).TotalMilliseconds;
        void Refresh()
        {
            tracker.BeginRefresh();
            source.Refresh();
            waiting = refreshAt = Elapsed();
        }
        Refresh();
        while (true)
        {
            token.ThrowIfCancellationRequested();
            if (queue.TryTake(out var batch, 200))
            {
                Process(batch);
                if (batch is { Refresh: true, Last: true } && waiting != null)
                {
                    if (tracker.EndRefresh()) refreshAt = Elapsed() - RefreshMs + RecheckMs;
                    Send(tracker.Settled);
                    (waiting, refreshed, state, error) = (null, true, "running", "");
                    healthy();
                    // 当前报警整份重发一遍（编号不变），丢过的包、没存上的都由此补上。
                    var current = tracker.Current;
                    post(current.Select(AlarmPacket.Event));
                    Store(current);
                    Pulse();
                    Snapshot();
                    snapshot = Elapsed();
                }
            }
            if (overflow()) throw new InvalidOperationException("报警来得太快，排队已满，重新连接");
            long now = Elapsed();
            if (waiting is long since && now - since > RefreshWaitMs)
                throw new TimeoutException("已连上报警服务器，但收不到它回传的消息。请检查本机防火墙和 DCOM 是否允许 WinCC 服务器回连，以及两边的 Windows 账户");
            if (now - pulse >= PulseMs)
            {
                source.Ping();
                Pulse();
                pulse = now;
            }
            if (refreshed && waiting == null)
            {
                if (now - snapshot >= SnapshotMs)
                {
                    Snapshot();
                    snapshot = now;
                }
                if (now - refreshAt >= RefreshMs) Refresh(); // 同时验证服务器还能回传消息
            }
        }
    }
}
