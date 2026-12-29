using System.Text;
using System.Text.Json;

namespace MicaCollector;

public sealed class AlarmTests : IDisposable
{
    readonly DirectoryInfo root = Directory.CreateTempSubdirectory();
    public void Dispose() => root.Delete(true);

    static RawAlarm Raw(string source, int mask, int state, long at, long since = 0, bool refresh = false, string message = "DEMO 过载", int type = 4,
        params (string, string)[] attributes) => new(source, "ALARM", message, type, 7, 800, at, since, mask, state, refresh,
        attributes.ToDictionary(a => a.Item1, a => a.Item2));

    static JsonElement Body(Packet p) => JsonDocument.Parse(p.Body).RootElement;

    [Fact]
    public void InAckOutKeepStableIds()
    {
        var tracker = new AlarmTracker();
        var came = tracker.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, attributes: [("CLASS NAME", "故障"), ("TYPENAME", "停机")]))!;
        Assert.Equal(("in", true, false, "故障", "停机", 1000L), (came.kind, came.active, came.acked, came.cls, came.typ, came.since));
        Assert.Matches("^[0-9a-f]{16}$", came.eid);
        var ack = tracker.Handle(Raw("DEMO_A", 2, 7, 2000, 1000))!;
        Assert.Equal(("ack", true, true, came.key), (ack.kind, ack.active, ack.acked, ack.key));
        var announced = Assert.Single(tracker.Current);
        Assert.Equal((came.eid, "in", true, 1000L), (announced.eid, announced.kind, announced.acked, announced.at));
        // 重启后 Refresh 再列一次，还是同一条
        var again = new AlarmTracker().Handle(Raw("DEMO_A", 0, 7, 2000, 1000, true))!;
        Assert.Equal((came.eid, came.key, "in"), (again.eid, again.key, again.kind));
        var gone = tracker.Handle(Raw("DEMO_A", 1, 5, 3000, 1000))!;
        Assert.Equal(("out", false, 3000L), (gone.kind, gone.active, gone.at));
        Assert.Empty(tracker.Current);
        Assert.Equal(3, new[] { came.eid, ack.eid, gone.eid }.Distinct().Count());
        // 恢复以后才确认，也记下来
        Assert.Equal("ack", tracker.Handle(Raw("DEMO_A", 2, 5, 4000))!.kind);
        // 同一个报警再来一次是新的一条
        Assert.NotEqual(came.eid, tracker.Handle(Raw("DEMO_A", 1, 3, 5000, 5000))!.eid);
    }

    [Fact]
    public void ServersWithoutMaskAndSharedSource()
    {
        var tracker = new AlarmTracker();
        Assert.Equal("in", tracker.Handle(Raw("DEMO_A", 0, 3, 1000))!.kind);
        Assert.Equal("out", tracker.Handle(Raw("DEMO_A", 0, 1, 2000))!.kind);
        Assert.Null(tracker.Handle(Raw("DEMO_A", 0, 1, 3000)));
        tracker.Handle(Raw("DEMO_B", 1, 3, 1000, attributes: ("MSG_NR", "1")));
        tracker.Handle(Raw("DEMO_B", 1, 3, 1000, attributes: ("MSG_NR", "2")));
        Assert.Equal(2, tracker.Count);
        var note = tracker.Handle(Raw("DEMO_C", 0, 0, 1000, type: 1))!;
        Assert.Equal(("event", "", false), (note.kind, note.key, note.active));
        Assert.Equal(2, tracker.Count);
    }

    [Fact]
    public void RefreshRemovesAlarmsThatEndedOffline()
    {
        var tracker = new AlarmTracker();
        tracker.Handle(Raw("DEMO_OLD", 1, 3, 1000));
        var kept = tracker.Handle(Raw("DEMO_KEEP", 1, 3, 1000, 1000))!;
        tracker.BeginRefresh();
        tracker.Handle(Raw("DEMO_KEEP", 0, 3, 1000, 1000, true));
        var fresh = tracker.Handle(Raw("DEMO_NEW", 1, 3, 9000, 9000))!; // Refresh 期间新来的不能被清掉
        Assert.Null(tracker.Handle(Raw("DEMO_UNACKED", 0, 1, 1000, 1000, true))); // 已恢复、没确认
        tracker.EndRefresh();
        Assert.Equal(new[] { kept.key, fresh.key }.Order(), tracker.Keys.Order());
    }

    [Fact]
    public void LateRefreshDoesNotReviveEndedAlarm()
    {
        var tracker = new AlarmTracker();
        tracker.Handle(Raw("DEMO_A", 1, 3, 1000, 1000));
        tracker.BeginRefresh();
        Assert.Equal("out", tracker.Handle(Raw("DEMO_A", 1, 1, 2000, 1000))!.kind);
        Assert.Null(tracker.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true)));
        tracker.EndRefresh();
        Assert.Empty(tracker.Keys);
        // 平时 Refresh 以服务器为准，它的时钟往回调过也一样
        tracker.BeginRefresh();
        tracker.Handle(Raw("DEMO_A", 0, 3, 500, 500, true)); // 时间对不上，收齐后才配
        tracker.EndRefresh();
        Assert.Equal(("in", 500L), (Assert.Single(tracker.Current).kind, tracker.Current[0].at));
    }

    [Fact]
    public void RefreshWithoutAttributesKeepsKey()
    {
        var tracker = new AlarmTracker();
        var a = tracker.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, false, "甲", attributes: ("MSG_NR", "1")))!;
        var b = tracker.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, false, "乙", attributes: ("MSG_NR", "2")))!;
        tracker.BeginRefresh();
        Assert.Null(tracker.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "甲")));
        Assert.Null(tracker.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "乙")));
        tracker.EndRefresh();
        Assert.Equal(new[] { a.key, b.key }.Order(), tracker.Keys.Order());
        // 反过来：先由 Refresh 列出（没编号），恢复时带编号
        var other = new AlarmTracker();
        var listed = other.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "甲"))!;
        Assert.Equal(listed.key, other.Handle(Raw("DEMO_A", 1, 1, 2000, 1000, false, "甲", attributes: ("MSG_NR", "1")))!.key);
        Assert.Empty(other.Keys);
    }

    [Fact]
    public void MissingNumberNeverMergesOrRevives()
    {
        (string, string) one = ("MSG_NR", "1"), two = ("MSG_NR", "2");
        // 恢复了的，迟到的无编号 Refresh 不能让它复活
        var a = new AlarmTracker();
        a.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, attributes: one));
        a.BeginRefresh();
        a.Handle(Raw("DEMO_A", 1, 1, 2000, 1000, attributes: one));
        Assert.Null(a.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true)));
        a.EndRefresh();
        Assert.Empty(a.Keys);
        // 无编号的甲认成 1 号以后，2 号的乙是另一个
        var b = new AlarmTracker();
        var first = b.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "甲"))!;
        Assert.Equal(first.key, b.Handle(Raw("DEMO_A", 2, 7, 1500, 1000, false, "甲", attributes: one))!.key);
        var second = b.Handle(Raw("DEMO_A", 1, 3, 2000, 2000, false, "乙", attributes: two))!;
        Assert.NotEqual(first.key, second.key);
        b.Handle(Raw("DEMO_A", 1, 5, 3000, 1000, false, "甲", attributes: one));
        Assert.Equal(second.key, Assert.Single(b.Keys));
        // 从不带编号的服务器：文字变了还是同一个
        var c = new AlarmTracker();
        c.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, false, "压力 5.1"));
        Assert.Equal("out", c.Handle(Raw("DEMO_A", 1, 1, 2000, 1000, false, "压力 4.9"))!.kind);
        Assert.Empty(c.Keys);
    }

    [Fact]
    public void SharedSourceWithoutNumbers()
    {
        var a = new AlarmTracker();
        a.BeginRefresh();
        a.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "甲"));
        a.Handle(Raw("DEMO_A", 0, 3, 1100, 1100, true, "乙"));
        a.EndRefresh();
        Assert.Equal(2, a.Keys.Length);
        // 补上编号、改了名，再来一条同名的，不能覆盖原来的
        a.Handle(Raw("DEMO_A", 0, 3, 1200, 1100, false, "乙", attributes: ("MSG_NR", "2")));
        a.Handle(Raw("DEMO_A", 0, 3, 1300, 1100, false, "丙", attributes: ("MSG_NR", "2")));
        a.Handle(Raw("DEMO_A", 1, 3, 1400, 1400, false, "乙"));
        Assert.Equal(3, a.Keys.Length);
        Assert.Equal(a.Count, a.Keys.Length);
        // 恢复时文字里的数变了，迟到的旧状态按出现时间认出来
        var b = new AlarmTracker();
        b.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, false, "压力 5.1", attributes: ("MSG_NR", "1")));
        b.BeginRefresh();
        b.Handle(Raw("DEMO_A", 1, 1, 2000, 1000, false, "压力 4.9", attributes: ("MSG_NR", "1")));
        b.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "压力 5.1"));
        Assert.True(b.EndRefresh()); // 期间有变化，要早点再核对
        b.BeginRefresh();
        Assert.False(b.EndRefresh());
        Assert.Empty(b.Keys);
        // 文字里的数一直在变，仍是同一条
        var c = new AlarmTracker();
        var came = c.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, false, "压力 5.1"))!;
        c.BeginRefresh();
        c.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "压力 5.3"));
        c.EndRefresh();
        var changed = Assert.Single(c.Current);
        Assert.Equal((came.eid, "压力 5.3"), (changed.eid, changed.text));
    }

    [Fact]
    public void AlarmsInTheSameMillisecondStaySeparate()
    {
        var live = new AlarmTracker();
        var a = live.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, false, "甲"))!;
        var b = live.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, false, "乙"))!;
        Assert.Equal(2, live.Count);
        // 重启后顺序反过来，仍是两条。没有消息编号的，历史可能多一条，这是取舍：守规范的服务器文字会变，不能按文字编号
        var again = new AlarmTracker();
        again.BeginRefresh();
        again.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "乙"));
        again.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "甲"));
        again.EndRefresh();
        again.Handle(Raw("DEMO_A", 1, 1, 2000, 1000, false, "乙"));
        Assert.Equal("甲", Assert.Single(again.Current).text);
        Assert.NotEqual(a.key, b.key);
        // Refresh 才列了甲，共用一个源的乙就恢复了：按规范是同一条，会先清掉甲；1 分钟后的核对必须补回来，编号不变
        var half = new AlarmTracker();
        half.BeginRefresh();
        half.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "甲"));
        half.Handle(Raw("DEMO_A", 1, 1, 2000, 1000, false, "乙"));
        Assert.True(half.EndRefresh());
        half.BeginRefresh();
        half.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "甲"));
        half.EndRefresh();
        Assert.Equal(a.eid, Assert.Single(half.Current).eid);
        Assert.Equal(a.key, Assert.Single(half.Keys));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void RefreshOrderDoesNotChangeIdentity(bool otherFirst)
    {
        var tracker = new AlarmTracker();
        var a = tracker.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, false, "甲", attributes: ("MSG_NR", "1")))!;
        string? b = null;
        for (int round = 0; round < 3; round++)
        {
            tracker.BeginRefresh();
            var rows = new[] { Raw("DEMO_A", 0, 3, 1000, 1000, true, "乙"), Raw("DEMO_A", 0, 3, 1000, 1000, true, "甲", attributes: ("MSG_NR", "1")) };
            foreach (var raw in otherFirst ? rows : rows.Reverse()) tracker.Handle(raw);
            tracker.EndRefresh();
            Assert.Equal(2, tracker.Count);
            Assert.Equal(a.eid, tracker.Current.Single(e => e.text == "甲").eid);
            string eid = tracker.Current.Single(e => e.text == "乙").eid;
            Assert.Equal(b ?? eid, eid);
            Assert.NotEqual(a.eid, b = eid);
        }
        Assert.Equal(a.key, tracker.Handle(Raw("DEMO_A", 1, 1, 2000, 1000, false, "甲", attributes: ("MSG_NR", "1")))!.key);
        Assert.Equal("乙", Assert.Single(tracker.Current).text);
    }

    [Fact]
    public void DeferredAlarmThatEndsMidRefreshKeepsItsStart()
    {
        var tracker = new AlarmTracker();
        tracker.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, false, "甲"));
        tracker.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, false, "丙"));
        tracker.BeginRefresh();
        Assert.Null(tracker.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "乙")));
        var gone = tracker.Handle(Raw("DEMO_A", 1, 1, 2000, 1000, false, "乙"))!;
        Assert.Equal(("in", "乙", gone.key), (tracker.Before!.kind, tracker.Before.text, tracker.Before.key));
        Assert.Equal("out", gone.kind);
        tracker.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "甲"));
        tracker.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "丙"));
        tracker.EndRefresh();
        Assert.Equal(new[] { "丙", "甲" }, tracker.Current.Select(e => e.text).Order(StringComparer.Ordinal));
    }

    [Fact]
    public void ReconnectNeverLosesAnOccurrence()
    {
        // 断线期间恢复又出现，重连时先来的是确认
        var a = new AlarmTracker();
        var first = a.Handle(Raw("DEMO_A", 1, 3, 1000, 1000))!;
        a.BeginRefresh();
        Assert.Equal("ack", a.Handle(Raw("DEMO_A", 2, 7, 9500, 9000))!.kind);
        Assert.Equal(("in", 9000L, first.key), (a.Before!.kind, a.Before.at, a.Before.key));
        Assert.NotEqual(first.eid, a.Before.eid);
        // 重连时先来的是恢复
        var b = new AlarmTracker();
        b.BeginRefresh();
        Assert.Equal("out", b.Handle(Raw("DEMO_A", 1, 1, 9500, 9000))!.kind);
        Assert.Equal(a.Before.eid, b.Before!.eid);
        b.EndRefresh();
        Assert.Empty(b.Keys);
        // 放着没配时又断线
        var c = new AlarmTracker();
        c.Handle(Raw("DEMO_A", 1, 3, 1000, 1000));
        c.BeginRefresh();
        Assert.Null(c.Handle(Raw("DEMO_A", 0, 3, 9000, 9000, true)));
        Assert.Equal(9000, Assert.Single(c.CancelRefresh()).at);
        // 放着没配时来了属性更新
        var d = new AlarmTracker();
        d.Handle(Raw("DEMO_A", 1, 3, 1000, 1000));
        d.BeginRefresh();
        d.Handle(Raw("DEMO_A", 0, 3, 9000, 9000, true));
        d.Handle(Raw("DEMO_A", 0x80, 3, 9100, 9000));
        Assert.Equal(("in", 9000L), (d.Before!.kind, d.Before.at));
        // 先来的是质量变化，再恢复
        var q = new AlarmTracker();
        q.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, message: "压力 5.1"));
        q.BeginRefresh();
        Assert.Equal(("in", 9000L), (q.Handle(Raw("DEMO_A", 8, 3, 9100, 9000, message: "压力 5.2"))!.kind, q.Current[0].at));
        q.Handle(Raw("DEMO_A", 0, 3, 9100, 9000, true, "压力 5.2"));
        q.EndRefresh();
        var ended = q.Handle(Raw("DEMO_A", 1, 1, 9500, 9000, message: "压力 4.8"))!;
        Assert.Equal(("out", 9000L, null), (ended.kind, ended.since, q.Before));
        Assert.Empty(q.Keys);
        // 平常的出现、恢复不会多记
        var e = new AlarmTracker();
        e.Handle(Raw("DEMO_A", 1, 3, 1000, 1000));
        e.Handle(Raw("DEMO_A", 1, 1, 2000, 1000));
        Assert.Null(e.Before);
    }

    [Fact]
    public void LateRefreshThenDisconnectDoesNotRevive()
    {
        var tracker = new AlarmTracker();
        tracker.Handle(Raw("DEMO_A", 1, 3, 1000, 1000));
        tracker.BeginRefresh();
        var gone = tracker.Handle(Raw("DEMO_A", 1, 1, 9500, 9000))!; // 断线期间换了一次，又恢复了
        Assert.Equal((9000L, 9000L), (gone.since, tracker.Before!.at));
        tracker.Handle(Raw("DEMO_A", 0, 3, 9000, 9000, true));
        Assert.Empty(tracker.CancelRefresh());
        Assert.Empty(tracker.Keys);
        // 文字变了的旧状态也一样；没恢复的，断线后仍只有一条
        var other = new AlarmTracker();
        other.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, message: "压力 5.1"));
        other.BeginRefresh();
        other.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "压力 5.3"));
        other.CancelRefresh();
        Assert.Single(other.Keys);
        other.BeginRefresh();
        other.Handle(Raw("DEMO_A", 1, 1, 2000, 1000, message: "压力 4.9"));
        other.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, "压力 5.3"));
        Assert.Empty(other.CancelRefresh());
        Assert.Empty(other.Keys);
    }

    [Fact]
    public void SubconditionChangeIsNotANewOccurrence()
    {
        var tracker = new AlarmTracker();
        var high = tracker.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, message: "高"))!;
        Assert.Equal(high.eid, tracker.Handle(Raw("DEMO_A", 0x20, 3, 1500, 1500, message: "高高"))!.eid);
        var ack = tracker.Handle(Raw("DEMO_A", 2, 7, 1800, 1500, message: "高高"))!;
        Assert.Equal(("ack", null, 1000L), (ack.kind, tracker.Before, ack.since));
        tracker.BeginRefresh();
        tracker.Handle(Raw("DEMO_A", 0, 7, 1800, 1500, true, "高高"));
        tracker.EndRefresh();
        Assert.Equal(high.eid, Assert.Single(tracker.Current).eid);
        var gone = tracker.Handle(Raw("DEMO_A", 1, 5, 2000, 1500, message: "高高"))!;
        Assert.Equal(("out", null, 1000L), (gone.kind, tracker.Before, gone.since));
    }

    /// <summary>
    /// 随机模拟一台守规范的服务器：出现、确认、恢复、升级、改文字、断线、核对和实时变化交错。
    /// 每次安静的核对之后，当前报警必须和服务器完全一致；看得到的每次出现都有记录，不多记、不重复。
    /// </summary>
    [Theory]
    [InlineData(false)]
    [InlineData(true)] // 消息编号时有时无
    public void RandomConformingServer(bool numbers)
    {
        for (int seed = 0; seed < 3000; seed++)
        {
            var random = new Random(seed);
            var tracker = new AlarmTracker();
            var state = new (bool On, bool Acked, long Start, long ActiveMs, long Last, int Text)[3];
            var real = new Dictionary<(string Src, long At), long>(); // 出现或升级的时间 → 这一次是什么时候出现的
            var starts = new HashSet<(string, long)>(); // 其中真正的出现，不含升级
            var must = new HashSet<(string, long)>(); // 采集端收到的消息里写明了的
            var log = new Dictionary<string, (string Src, long At)>();
            var pending = new Queue<RawAlarm>();
            bool online = true, clean = true;
            long now = 1000;
            void Keep(AlarmEvent? e) { if (e is { kind: "in" }) log[e.eid] = (e.src, e.at); }
            void Live(RawAlarm raw)
            {
                if (starts.Contains((raw.Source, raw.ActiveMs))) must.Add((raw.Source, raw.ActiveMs));
                var e = tracker.Handle(raw);
                Keep(tracker.Before);
                Keep(e);
            }
            RawAlarm Row(int i, int mask, bool refresh) => Raw("DEMO_" + i, mask, 1 | (state[i].On ? 2 : 0) | (state[i].Acked ? 4 : 0), state[i].Last,
                state[i].ActiveMs, refresh, "压力 " + state[i].Text, 4, numbers && random.Next(2) == 0 ? [("MSG_NR", "7" + i)] : []);
            void Finish()
            {
                while (pending.Count > 0) Live(pending.Dequeue());
                tracker.EndRefresh();
                foreach (var e in tracker.Settled.Concat(tracker.Current)) Keep(e);
            }
            void Refresh()
            {
                tracker.BeginRefresh();
                clean = true;
                foreach (int i in Enumerable.Range(0, 3).OrderBy(_ => random.Next()))
                    if (state[i].On || !state[i].Acked && state[i].Start > 0) pending.Enqueue(Row(i, 0, true));
            }
            for (int step = 0; step < 40; step++)
            {
                now += random.Next(1, 50);
                int i = random.Next(3), action = random.Next(8);
                ref var s = ref state[i];
                int mask = 0;
                if (action <= 1 && !s.On) { s = (true, false, now, now, now, random.Next(3)); mask = random.Next(2) == 0 ? 1 : 0x21; real[("DEMO_" + i, now)] = now; starts.Add(("DEMO_" + i, now)); }
                else if (action == 2 && s.On) { s.On = false; s.Last = now; s.Text = random.Next(3); mask = 1; }
                else if (action == 3 && !s.Acked && s.Start > 0) { s.Acked = true; s.Last = now; mask = 2; }
                else if (action == 4 && s.On && online) { s.ActiveMs = s.Last = now; s.Text = random.Next(3); mask = 0x20; real[("DEMO_" + i, now)] = s.Start; }
                else if (action == 5 && (s.On || !s.Acked && s.Start > 0)) { s.Last = now; s.Text = random.Next(3); mask = random.Next(2) == 0 ? 0x40 : 8; }
                else if (action == 6 && !online) { online = true; Refresh(); }
                else if (action == 7 && online)
                {
                    online = false;
                    bool restart = !numbers && random.Next(3) == 0;
                    foreach (var e in tracker.CancelRefresh()) Keep(e);
                    pending.Clear();
                    if (restart) tracker = new AlarmTracker(); // 采集程序重启，什么都不记得
                }
                if (mask != 0 && online)
                {
                    clean = false;
                    Live(Row(i, mask, false));
                }
                if (pending.Count > 0 && random.Next(2) == 0) Live(pending.Dequeue());
            }
            if (!online) { foreach (var e in tracker.CancelRefresh()) Keep(e); pending.Clear(); }
            Finish();
            Refresh();
            Finish();
            Assert.True(clean);
            Assert.True(state.Select((x, i) => (x, i)).Where(p => p.x.On).Select(p => "DEMO_" + p.i).SequenceEqual(tracker.Current.Select(e => e.src).Order()), $"当前报警不一致，种子 {seed}");
            Assert.True(log.Values.Distinct().Count() == log.Count, $"同一次出现记了两条，种子 {seed}");
            foreach (var e in tracker.Current)
            {
                var s = state[e.src[^1] - '0'];
                // 只收到过升级时间的，分不出是不是上一次，不查
                if (must.Contains((e.src, s.Start))) Assert.True(real[(e.src, e.at)] == s.Start, $"当前报警还是上一次的，种子 {seed}");
                Assert.True(e.acked == s.Acked && e.text == "压力 " + s.Text, $"状态或文字不对，种子 {seed}");
            }
            foreach (var x in log.Values) Assert.True(real.ContainsKey(x), $"多记 {x}，种子 {seed}");
            // 升级和断线、核对挤在一起时，出现时间可能记成升级的时间，但这一次一定要有记录
            var kept = log.Values.Select(x => (x.Src, real[x])).ToHashSet();
            foreach (var x in must) Assert.True(kept.Contains(x), $"漏记 {x}，种子 {seed}");
        }
    }

    [Fact]
    public void SameNameDifferentTimeWaitsForExactMatch()
    {
        var tracker = new AlarmTracker();
        var a = tracker.Handle(Raw("DEMO_A", 1, 3, 1000, 1000, attributes: ("MSG_NR", "1")))!;
        tracker.BeginRefresh();
        tracker.Handle(Raw("DEMO_A", 0, 3, 1500, 1500, true));
        tracker.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true, attributes: ("MSG_NR", "1")));
        tracker.EndRefresh();
        Assert.Equal(2, tracker.Count);
        Assert.Equal(a.eid, tracker.Current.Single(e => e.at == 1000).eid);
        tracker.Handle(Raw("DEMO_A", 1, 1, 2000, 1000, attributes: ("MSG_NR", "1")));
        Assert.Equal(1500, Assert.Single(tracker.Current).at);
        // 断线期间恢复又来了一次：还是同一个对象，新的一条
        var again = new AlarmTracker();
        var first = again.Handle(Raw("DEMO_A", 1, 3, 1000, 1000))!;
        again.BeginRefresh();
        again.Handle(Raw("DEMO_A", 0, 3, 9000, 9000, true));
        again.EndRefresh();
        var second = Assert.Single(again.Current);
        Assert.Equal(first.key, second.key);
        Assert.NotEqual(first.eid, second.eid);
    }

    [Fact]
    public void SameTextDifferentNumbersSurviveRefreshWithoutNumbers()
    {
        var tracker = new AlarmTracker();
        void Refresh()
        {
            tracker.BeginRefresh();
            tracker.Handle(Raw("DEMO_A", 0, 3, 1000, 1000, true));
            tracker.Handle(Raw("DEMO_A", 0, 3, 1500, 1500, true));
            tracker.EndRefresh();
        }
        Refresh(); // 刚启动，只有 Refresh
        var keys = tracker.Keys.Order().ToArray();
        Assert.Equal(2, keys.Length);
        Refresh();
        Assert.Equal(keys, tracker.Keys.Order());
        // 带编号的恢复，只去掉出现时间对得上的那一条
        tracker.Handle(Raw("DEMO_A", 1, 1, 2000, 1500, false, attributes: ("MSG_NR", "2")));
        Assert.Equal(1000, Assert.Single(tracker.Current).at);
    }

    [Theory]
    [InlineData(1000)]
    [InlineData(0)] // 服务器不填出现时间
    public void IdenticalAlarmsAreCountedSeparately(long since)
    {
        var tracker = new AlarmTracker();
        tracker.Handle(Raw("DEMO_A", 1, 3, 1000, since, attributes: ("MSG_NR", "1")));
        tracker.Handle(Raw("DEMO_A", 1, 3, 1000, since, attributes: ("MSG_NR", "2")));
        for (int round = 0; round < 3; round++)
        {
            tracker.BeginRefresh();
            tracker.Handle(Raw("DEMO_A", 0, 3, 1000, since, true));
            tracker.Handle(Raw("DEMO_A", 0, 3, 1000, since, true));
            tracker.EndRefresh();
            Assert.Equal(2, tracker.Count);
        }
        // 一条恢复了还没确认，Refresh 仍会列它：不能清掉另一条，先后顺序都一样
        tracker.Handle(Raw("DEMO_A", 1, 1, 2000, since, attributes: ("MSG_NR", "2")));
        foreach (int first in new[] { 1, 3, 1 })
        {
            tracker.BeginRefresh();
            tracker.Handle(Raw("DEMO_A", 0, first, 1000, since, true));
            tracker.Handle(Raw("DEMO_A", 0, 4 - first, 1000, since, true));
            tracker.EndRefresh();
            Assert.Equal(1, tracker.Count);
        }
        // 同一轮里有的带编号、有的不带
        foreach (var (state, expected) in new[] { (3, 2), (3, 2), (1, 1), (1, 1) })
        {
            tracker.BeginRefresh();
            tracker.Handle(Raw("DEMO_A", 0, state, 1000, since, true));
            tracker.Handle(Raw("DEMO_A", 0, 3, 1000, since, true, attributes: ("MSG_NR", "1")));
            tracker.EndRefresh();
            Assert.Equal(expected, tracker.Count);
        }
    }

    [Fact]
    public void HurrySendsNewPacketsBeforeResends()
    {
        var source = new Source { Code = 'A', Target = "192.0.2.3", Key = Convert.ToBase64String(new byte[32]) };
        var types = new List<byte>();
        var sender = new Delivery(source, b => types.Add(ProtocolTests.Open(b, new byte[32])[4]), _ => { });
        sender.Post(Enumerable.Range(0, 3).Select(_ => AlarmPacket.Event(new AlarmTracker().Handle(Raw("DEMO_A", 1, 3, 1000))!)));
        for (int i = 0; i < 3; i++) sender.Step(0);
        sender.Post([AlarmPacket.Pulse("running", "", 0), AlarmPacket.Pulse("running", "", 0)]);
        sender.Hurry();
        for (int i = 0; i < 2; i++) sender.Step(5000);
        Assert.Equal(new byte[] { 4, 4, 4, 5, 5 }, types);
        Assert.True(sender.Drained);
    }

    [Fact]
    public void AckBeforeFirstRefreshIsRecorded()
    {
        var tracker = new AlarmTracker();
        tracker.BeginRefresh();
        Assert.Equal("ack", tracker.Handle(Raw("DEMO_A", 2, 7, 2000, 1000))!.kind);
        Assert.Equal(("in", 1000L), (tracker.Before!.kind, tracker.Before.at));
        tracker.Handle(Raw("DEMO_A", 0, 7, 2000, 1000, true));
        Assert.Null(tracker.Before);
        tracker.EndRefresh();
        var now = Assert.Single(tracker.Current);
        Assert.Equal(("in", 1000L, true), (now.kind, now.at, now.acked));
    }

    [Fact]
    public async Task LoopRetriesFailedArchive()
    {
        string path = Path.Combine(root.FullName, "blocked");
        File.WriteAllText(path, "");
        using var stop = new CancellationTokenSource(TimeSpan.FromSeconds(20));
        var loop = new AlarmLoop(() => new FakeServer(s => s.Send([Raw("DEMO_A", 0, 0, 1000, type: 1)], false, false)), _ => { }, new AlarmLog(path),
            s => { }, _ => { try { File.Delete(path); } catch (UnauthorizedAccessException) { } }, new FastClock());
        var run = Task.Run(() => loop.Run(stop.Token));
        while (!new AlarmLog(path).Replay(0, 5000).Any()) await Task.Delay(20, stop.Token);
        stop.Cancel();
        await run;
    }

    [Fact]
    public void AckNeverStartsNewOccurrence()
    {
        var tracker = new AlarmTracker();
        var came = tracker.Handle(Raw("DEMO_A", 1, 3, 1000))!; // 服务器不填出现时间
        Assert.Equal("ack", tracker.Handle(Raw("DEMO_A", 2, 7, 2000))!.kind);
        Assert.Equal((came.eid, 1000L, true), (tracker.Current[0].eid, tracker.Current[0].at, tracker.Current[0].acked));
        var undone = tracker.Handle(Raw("DEMO_A", 2, 3, 3000))!; // 又变回没确认
        Assert.Equal((came.eid, "in", false), (undone.eid, undone.kind, undone.acked));
        Assert.Equal(0, new AlarmTracker().Handle(Raw("DEMO_A", 0, 3, 5000, refresh: true))!.since); // 不知道什么时候出现的
        // 断线期间恢复后又来了一次
        var timed = new AlarmTracker();
        var first = timed.Handle(Raw("DEMO_A", 1, 3, 1000, 1000))!;
        Assert.NotEqual(first.eid, timed.Handle(Raw("DEMO_A", 0, 3, 9000, 9000, true))!.eid);
    }

    [Fact]
    public void TrackingEventsIgnoredAndEmptyMessagesTellApart()
    {
        var tracker = new AlarmTracker();
        Assert.Null(tracker.Handle(Raw("DEMO_A", 0, 0, 1000, type: 2)));
        var one = tracker.Handle(Raw("DEMO_A", 0, 0, 1000, message: "", type: 1, attributes: ("TEXT01", "甲")))!;
        var two = tracker.Handle(Raw("DEMO_A", 0, 0, 1000, message: "", type: 1, attributes: ("TEXT01", "乙")))!;
        Assert.Equal("甲", one.text);
        Assert.NotEqual(one.eid, two.eid);
    }

    [Fact]
    public void FailedWriteIsRetried()
    {
        var e = new AlarmTracker().Handle(Raw("DEMO_A", 1, 3, 1000, 1000))!;
        string path = Path.Combine(root.FullName, "blocked");
        File.WriteAllText(path, ""); // 同名文件挡住目录
        var log = new AlarmLog(path);
        Assert.ThrowsAny<IOException>(() => log.Append([e], 5000));
        File.Delete(path);
        log.Append([e], 5000);
        Assert.Single(log.Replay(0, 5000));
    }

    [Fact]
    public void LongTextFitsOnePacket()
    {
        string Wide(int n) => string.Concat(Enumerable.Repeat("故\"", n));
        var e = AlarmPacket.Fit(new("0123456789abcdef", "0123456789abcdef", "in", true, false, 1, 1, 5,
            "A\0B\r\n" + Wide(400), Wide(200), Wide(200), Wide(200), Wide(200), Wide(200)));
        var packet = AlarmPacket.Event(e);
        Assert.InRange(packet.Body.Length, 1, V4.MaxBody);
        Assert.Equal(((byte)4, 0u, (ushort)1), (packet.Type, packet.Version, packet.Count));
        Assert.StartsWith("A B", e.text);
        Assert.DoesNotContain(e.text, char.IsControl);
        // 表情符号占两个字符，不能从中间截断
        var emoji = AlarmPacket.Fit(e with { text = "a" + string.Concat(Enumerable.Repeat("😀", 200)), src = "", cond = "", cls = "", typ = "", area = "" });
        Assert.DoesNotContain("\\ud", Encoding.UTF8.GetString(AlarmPacket.Event(emoji).Body));
        var parts = AlarmPacket.Snapshot(3, Enumerable.Range(0, 120).Select(i => i.ToString("x16")).ToArray()).ToArray();
        Assert.Equal(3, parts.Length);
        Assert.All(parts, p => Assert.InRange(p.Body.Length, 1, V4.MaxBody));
        Assert.Equal(120, parts.Sum(p => Body(p).GetProperty("keys").GetArrayLength()));
        Assert.Equal(1, Body(Assert.Single(AlarmPacket.Snapshot(1, []))).GetProperty("total").GetInt32());
    }

    [Fact]
    public void LogDeduplicatesSurvivesTornLineAndReplays()
    {
        const long day = 86400000;
        var tracker = new AlarmTracker();
        var a = tracker.Handle(Raw("DEMO_A", 1, 3, 1000, 1000))!;
        var b = tracker.Handle(Raw("DEMO_B", 1, 3, 2000, 2000))!;
        new AlarmLog(root.FullName).Append([a, a], 100 * day);
        string path = root.GetFiles().Single().FullName;
        File.AppendAllText(path, "\n{\"eid\":\"断电");
        var next = new AlarmLog(root.FullName);
        next.Append([a, b], 100 * day + 5);
        Assert.Equal(new[] { a.eid, b.eid }, next.Replay(0, 5000).Select(p => Body(p).GetProperty("eid").GetString()));
        Assert.Equal(b.eid, Body(Assert.Single(next.Replay(2000, 2001))).GetProperty("eid").GetString());
        next.Append([a with { eid = "00000000000000aa" }], 140 * day);
        Assert.Single(root.GetFiles()); // 超过 30 天的删掉
    }

    [Fact]
    public void AlarmsAreResentButStateIsNot()
    {
        var source = new Source { Code = 'A', Target = "192.0.2.3", Key = Convert.ToBase64String(new byte[32]) };
        var sent = new List<byte>();
        var sender = new Delivery(source, b => sent.Add(ProtocolTests.Open(b, new byte[32])[4]), _ => { });
        sender.Post([AlarmPacket.Event(new AlarmTracker().Handle(Raw("DEMO_A", 1, 3, 1000))!), AlarmPacket.Pulse("running", "", 1)]);
        foreach (long t in new[] { 0L, 5, 2100, 60100, 900100 }) sender.Step(t);
        Assert.Equal(new byte[] { 4, 5, 4, 4, 4 }, sent);
        Assert.False(sender.Step(9999999));
    }

    [Fact]
    public void SessionNeverGoesBackWithTheClock()
    {
        var source = new Source { Code = 'A', Target = "192.0.2.3", Key = Convert.ToBase64String(new byte[32]) };
        const ulong last = 9_000_000_000_000;
        Assert.Equal(last + 1, new Delivery(source, _ => { }, _ => { }, null, last).Session);
        Assert.InRange(new Delivery(source, _ => { }, _ => { }).Session, 1_700_000_000_000ul, last);
    }

    sealed class FakeServer(Action<FakeServer> onRefresh) : IAlarmSource
    {
        public Action<RawAlarm[], bool, bool> Send = (_, _, _) => { };
        public bool Broken, Disposed;
        public void Connect(Action<RawAlarm[], bool, bool> onEvents) => Send = onEvents;
        public void Refresh() => onRefresh(this);
        public void Ping() { if (Broken) throw new IOException("模拟断线"); }
        public void Dispose() => Disposed = true;
    }

    sealed class FastClock : TimeProvider
    {
        // 真实 1 毫秒当 100 毫秒过
        readonly long start = TimeProvider.System.GetTimestamp();
        public override long GetTimestamp() => start + (TimeProvider.System.GetTimestamp() - start) * 100;
    }

    [Fact]
    public async Task LoopReconnectsAndSendsSnapshots()
    {
        var servers = new List<FakeServer>();
        var packets = new List<Packet>();
        var statuses = new List<AlarmStatus>();
        using var stop = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var loop = new AlarmLoop(() =>
        {
            int n = servers.Count;
            var server = new FakeServer(s =>
            {
                s.Send([Raw("DEMO_STAYS", 0, 3, 1000, 1000, true)], true, false);
                s.Send(n == 0 ? [Raw("DEMO_ENDS", 0, 3, 2000, 2000, true)] : [], true, true);
            });
            servers.Add(server);
            return server;
        }, list => { lock (packets) packets.AddRange(list); }, new AlarmLog(root.FullName), s => { lock (statuses) statuses.Add(s); }, _ => { }, new FastClock());
        var run = Task.Run(() => loop.Run(stop.Token));
        int[] Snapshots() { lock (packets) return packets.Where(p => p.Type == 5).Select(Body).Where(b => b.GetProperty("snap").GetInt32() > 0).Select(b => b.GetProperty("keys").GetArrayLength()).ToArray(); }
        async Task Until(Func<bool> ready) { while (!ready()) await Task.Delay(20, stop.Token); }
        await Until(() => Snapshots().Length >= 2);                 // 连上后一份，之后定时再发
        Assert.All(Snapshots(), n => Assert.Equal(2, n));
        servers[0].Broken = true;
        await Until(() => servers.Count == 2 && Snapshots().Last() == 1); // 断线期间恢复的从快照里消失
        Assert.True(servers[0].Disposed);
        lock (statuses) Assert.Contains(statuses, s => s is { State: "error", Error: "模拟断线" });
        lock (packets) Assert.DoesNotContain(packets, p => p.Type == 4 && Body(p).GetProperty("kind").GetString() == "out"); // 不补造恢复事件
        await Until(() => { lock (packets) return packets.Count(p => p.Type == 4) >= 5; }); // 定时重发当前报警
        Assert.Equal(2, new AlarmLog(root.FullName).Replay(0, 9000).Count());
        stop.Cancel();
        await run;
    }

    [Fact]
    public async Task EventsReceivedBeforeDisconnectAreKept()
    {
        var packets = new List<Packet>();
        using var stop = new CancellationTokenSource(TimeSpan.FromSeconds(20));
        var loop = new AlarmLoop(() => new FakeServer(s =>
        {
            s.Send([Raw("DEMO_A", 0, 0, 1000, type: 1)], false, false);
            throw new IOException("模拟断线");
        }), list => { lock (packets) packets.AddRange(list); }, new AlarmLog(root.FullName),
            s => { if (s.State == "error") stop.Cancel(); }, _ => { }, new FastClock());
        await Task.Run(() => loop.Run(stop.Token));
        Assert.Single(packets, p => p.Type == 4);
        Assert.Single(new AlarmLog(root.FullName).Replay(0, 5000));
    }

    [Fact]
    public async Task NoCallbackIsReportedAndNoSnapshotSent()
    {
        var packets = new List<Packet>();
        using var stop = new CancellationTokenSource(TimeSpan.FromSeconds(20));
        string error = "";
        var loop = new AlarmLoop(() => new FakeServer(_ => { }), list => { lock (packets) packets.AddRange(list); }, new AlarmLog(root.FullName),
            s => { Assert.NotEqual("running", s.State); if (s.State == "error") { error = s.Error; stop.Cancel(); } }, _ => { }, new FastClock());
        await Task.Run(() => loop.Run(stop.Token));
        Assert.Contains("回连", error);
        lock (packets) Assert.All(packets, p => Assert.Equal(0, Body(p).GetProperty("snap").GetInt32()));
    }

    [Fact]
    public void NativeLayout() => AeLayout.Assert();
}
