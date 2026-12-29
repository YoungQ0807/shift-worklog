"""评审回归：采集时钟、周期、审计、报警、运行维护。"""

import base64
import errno
import json
import socket
import subprocess
from concurrent.futures import Future
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app import feishu, secretbox
from app.db import SessionLocal
from app.models import AuditLog, WinccEvent, WinccPoint, WinccReport, WinccSource
from app.wincc import protocol as v4
from app.wincc import receiver, reports, store

IP = "192.0.2.65"
KEY = bytes(range(32))


SEALERS = {}


def seal(p):
    """像真的采集机：一个来源一直用同一个会话，计数器连续"""
    return v4.encode(p, SEALERS.setdefault(p.source, v4.Sealer(KEY, p.source)))
URL = "/api/wincc"
T = receiver.millis() // 3600000 * 3600 - 7200
NOW = T * 1000


class Device:
    def __init__(self, src, kind=1):
        self.src = src
        with SessionLocal() as db:
            db.add(
                WinccSource(
                    code=src,
                    name="DEMO_" + src,
                    allowed_ip=IP,
                    enabled=True,
                    key_enc=secretbox.encrypt(base64.b64encode(KEY).decode()),
                )
            )
            db.commit()
        self.r = receiver.Receiver(NOW)
        self.tag = "DEMO_" + src + "_TEST"
        self.table(kind, 1)
        self.pid = self.r.tables[src, self.version][1]

    @property
    def live(self):
        return self.r.live[self.src]

    def send(self, p, at):
        return self.r.receive(seal(p), IP, at)

    def table(self, kind, seq):
        tags = ((1, kind, self.tag, "原名", "m"),)
        self.version = v4.table_version(tags)
        assert self.send(v4.Packet(2, self.src, 0, NOW, seq, NOW, self.version, points=tags), NOW)

    def beat(self, at=0, step=1, seq=2, session=NOW, offset=0):
        return self.send(
            v4.Packet(
                3,
                self.src,
                0,
                session,
                seq,
                NOW + at + offset,
                self.version,
                heartbeat=dict(protocol="ua", state="running", points=1, good=1, period_ms=step * 1000),
            ),
            NOW + at,
        )

    def value(self, sec, val=1.0, delay=0, flags=0, quality=192):
        p = v4.Packet(
            1,
            self.src,
            flags,
            NOW,
            10 + sec,
            NOW + sec * 1000,
            self.version,
            sample_ms=NOW + sec * 1000,
            values=((1, 1, quality, 0, val),),
        )
        return self.send(p, NOW + sec * 1000 + delay)


def test_clock_and_future_error(client, admin_h):
    d = Device("C")
    assert d.value(0, delay=6500)
    assert d.live["clock_offset"] == -6500
    assert receiver.state(d.live, NOW + 11500) == "online"
    assert d.value(0, delay=12000, flags=1)
    assert receiver.state(d.live, NOW + 12000) == "stale"
    assert d.live["clock_offset"] == -6500
    assert not d.value(400, delay=-350000)
    assert d.beat(51000, offset=350000)
    d.r.tick(NOW + 51000)
    rows = client.get(URL + "/live", headers=admin_h).json()["sources"]
    src = next(s for s in rows if s["code"] == d.src)
    assert src["clock_offset"] == 350000 and "350000 ms" in src["error"]
    assert d.value(52)
    assert not d.live.get("clock_error")


def test_heartbeat_replay_rollback(client):
    d = Device("D")
    assert d.beat(seq=7)
    d.r.tick(NOW)
    d.r = receiver.Receiver(NOW)
    assert not d.beat(20000, seq=7)
    assert not d.beat(21000, seq=6)
    assert receiver.state(d.live, NOW + 21000) == "offline"
    assert d.beat(22000, seq=1, session=NOW + 1000)
    assert not d.beat(23000, seq=10, session=NOW - 5000)
    assert not d.beat(83000, seq=1, session=NOW + 1000)
    assert d.beat(83000, seq=11, session=NOW - 5000)
    assert not d.beat(84000, seq=7, session=NOW)
    assert d.live["last_at"] == NOW + 83000


@pytest.mark.parametrize("code,step", [("E", 2), ("F", 5), ("G", 10)])
def test_slow_sampling_and_reconnection(client, admin_h, code, step):
    d = Device(code, 2)
    assert d.beat(step=step)
    for second in range(0, 60, step):
        assert d.value(second, int(second > 0))
    last = 60 - step
    assert d.r.completeness(code, T + last, 1) == 1
    d.live["last_at"] = NOW + (last + step * 3) * 1000
    assert receiver.state(d.live, d.live["last_at"]) == "online"
    assert receiver.state(d.live, d.live["last_at"] + 1) == "stale"
    d.r.tick(NOW + 70000)
    sources = client.get(URL + "/live", headers=admin_h).json()["sources"]
    assert next(s for s in sources if s["code"] == code)["period_ms"] == step * 1000
    d.r = receiver.Receiver(NOW + 70000)
    assert d.r.completeness(code, T + 59, 1) == 1
    args = dict(points=str(d.pid), start=NOW, end=NOW + 60000)
    trend = client.get(URL + "/trend", params=args, headers=admin_h).json()
    assert trend["step"] == step and trend["series"][0]["avg"] == [0] + [1] * (60 // step - 1)
    with SessionLocal() as db:
        report = WinccReport(point_ids=[d.pid], lang="zh", name="DEMO")
        row = reports.preview(db, report, (T, T + 60, ""))["rows"][0]
        assert row["starts"] == 1 and row["completeness"] == 1
        assert row["run_hours"] == pytest.approx((60 - step) / 3600)
    assert d.value(120)
    assert d.r.completeness(code, T + 120, 1) == pytest.approx((60 // step + 1) / (120 // step + 1))
    assert d.value(3721 + step - 1)
    assert d.r.completeness(code, T + 3720 + step, 1) == 1


def test_changed_period_and_multi_point_trend(client, admin_h):
    d = Device("H", 2)
    fast = Device("I")
    assert d.beat(step=5)
    for sec in range(0, 60, 5):
        assert d.value(sec, int(sec != 55))
    assert d.beat(60000, step=10, seq=111)
    for sec in range(60, 120, 10):
        assert d.value(sec)
    d.r.tick(NOW + 140000)
    assert d.r.completeness(d.src, T + 119, 1) == 1
    # 先前分钟应按 5 秒记录末值，才能在跨分钟时统计启动。
    with SessionLocal() as db:
        rep = WinccReport(name="DEMO", lang="en", point_ids=[d.pid])
        row = reports.preview(db, rep, (T, T + 120, ""))["rows"][0]
        assert row["completeness"] == 1 and row["starts"] == 1
        assert row["run_hours"] == pytest.approx(115 / 3600)
    params = dict(points=f"{fast.pid},{d.pid}", start=NOW, end=NOW + 120000)
    for limit, wanted in [(1500, 10), (2, 60)]:
        result = client.get(URL + "/trend", params=params | {"max": limit}, headers=admin_h).json()
        assert result["step"] == wanted and len(result["series"]) == 2
    assert result["series"][1]["avg"] == pytest.approx([11 / 12, 1])
    assert client.get(URL + "/trend", params=params | {"end": NOW + 60000}, headers=admin_h).json()["step"] == 5
    # 明确走小时表路径和跨整点的两端分钟路径，不能访问 SQLAlchemy Row.t。
    with SessionLocal() as db:
        assert reports.preview(db, rep, (T - 60, T + 3660, ""))["rows"][0]["last"] == 1
    hourly = client.get(URL + "/trend", params=params | {"end": NOW + 3600000, "max": 1}, headers=admin_h).json()
    assert hourly["step"] == 3600 and hourly["series"][1]["avg"] == pytest.approx([17 / 18])


def test_latest_kind_and_keep_manual_settings(client):
    d = Device("J")
    with SessionLocal() as db:
        p = db.get(WinccPoint, d.pid)
        p.decimals, p.alias, p.unit = 4, "人工", "kg"
        db.commit()
    for kind, seq, want in [(2, 3, "bool"), (1, 2, "bool"), (1, 4, "number")]:
        d.table(kind, seq)
        with SessionLocal() as db:
            p = db.get(WinccPoint, d.pid)
            assert (p.kind, p.decimals, p.alias, p.unit) == (want, 4, "人工", "kg")


def test_alarms_debounce_recovery_retention(client):
    d = Device("K")
    d.r.limits[d.pid] = (10, 110, 5, 5)
    # 慢钟仍能报警。短时坏点不触发，也不清空越限计时。
    for sec, v in enumerate([111, 109, 111, 111, 111, 111, 111, 111, 111, 111, 111, 111, 110, 109.5, 109]):
        assert d.value(sec, v, delay=8000, quality=0 if sec == 5 else 192)
    assert [(e["kind"], e["at"]) for e in d.r.events] == [("hi", NOW + 7000), ("normal", NOW + 14000)]
    for sec, v in enumerate([9] * 6 + [10.5, 11], 15):
        assert d.value(sec, v, delay=8000)
    assert [e["kind"] for e in d.r.events] == ["hi", "normal", "lo", "normal"]
    d.r.tick(NOW + 31000)
    cutoff = NOW - 365 * store.DAY * 1000
    with SessionLocal() as db:
        assert not db.scalar(select(AuditLog.id).where(AuditLog.entity == "wincc_events"))
        db.add_all(WinccEvent(source=d.src, kind="offline", at=t) for t in (cutoff - 1, cutoff))
        db.commit()
    d.r.cleanup(NOW)
    with SessionLocal() as db:
        assert list(db.scalars(select(WinccEvent.at).where(WinccEvent.source == d.src, WinccEvent.at < NOW))) == [
            cutoff
        ]


def test_screen_audit_counts(client, admin_h):
    layout = {"items": [{"id": 1, "x": 10}, {"id": 2}], "pipes": [{"id": "p", "label": "DEMO_" + "Z" * 100000}]}
    screen = client.post(URL + "/screens", headers=admin_h, json=dict(name_zh="旧", data=layout)).json()
    layout["items"] = [{"id": 1, "x": 12}, {"id": 3}]
    layout["pipes"].append({"id": "q"})
    response = client.put(
        URL + "/screens/" + str(screen["id"]),
        headers=admin_h,
        json=dict(name_zh="新", data=layout, base_version=screen["version"]),
    )
    assert response.json()["data"] == layout
    with SessionLocal() as db:
        log = db.scalar(
            select(AuditLog)
            .where(AuditLog.entity == "wincc_screen", AuditLog.action == "update")
            .order_by(AuditLog.id.desc())
        )
        assert json.loads(log.old_value) == {"name_zh": "旧"} and json.loads(log.new_value) == {"name_zh": "新"}
        assert log.extra == dict(items=dict(added=1, removed=1, changed=1), pipes=dict(added=1, removed=0, changed=0))


@pytest.mark.parametrize(
    "lang,number,on", [("zh", "1,180,000.00", "开"), ("en", "1,180,000.00", "On"), ("sr", "1.180.000,00", "Uključeno")]
)
def test_feishu_format(lang, number, on):
    line = reports._line(
        dict(name="DEMO", unit="m", kind="number", avg=1180000, min=1, max=None, last=3, completeness=1), 2, lang
    )
    assert number in line and "e+" not in line
    switch = reports._line(dict(name="DEMO", kind="bool", starts=2, run_hours=1, last=1), 0, lang)
    assert switch.endswith(on) and reports.LABELS["stats"][reports.LANGS.index(lang)] not in switch


def test_scheduled_send_only_one_audit(client, monkeypatch):
    d = Device("L")
    monkeypatch.setattr(feishu, "config", lambda db: ("DEMO", None))
    monkeypatch.setattr(feishu, "post_message", lambda *args: None)
    with SessionLocal() as db:
        r = WinccReport(
            name="DEMO", kind="daily", lang="zh", time="07:30", point_ids=[d.pid], enabled=True, feishu=True
        )
        db.add(r)
        db.commit()
        previous = db.scalar(select(func.max(AuditLog.id))) or 0
        for _ in range(2):
            reports.run_due(datetime(2026, 12, 26, 8))
        actions = list(
            db.scalars(
                select(AuditLog.action).where(
                    AuditLog.id > previous,
                    AuditLog.entity == "wincc_report",
                    AuditLog.entity_id == str(r.id),
                    AuditLog.action.in_(["feishu", "schedule"]),
                    AuditLog.user_id.is_(None),
                )
            )
        )
        assert actions == ["feishu"]
        db.delete(r)
        db.commit()


def test_firewall_retry_without_stopping_and_redacted_log(monkeypatch, caplog):
    calls = []

    def submit(fn, *args):
        calls.append(args)
        f = Future()
        if len(calls) == 1:
            f.set_exception(subprocess.CalledProcessError(3, ["DEMO_SECRET"]))
        else:
            f.set_result(None)
        return f

    monkeypatch.setattr(receiver.FIREWALL_POOL, "submit", submit)
    rules = receiver.Firewall()
    target = (5100, [IP])
    for t in (0, 5000, 180000):
        rules.sync(t, target)
    assert calls == [target]
    assert "退出码 3" in caplog.text and "DEMO_SECRET" not in caplog.text
    rules.sync(185000, target)
    assert calls == [target, target]
    assert "占用" in receiver.reason(OSError(errno.EADDRINUSE, "DEMO_SECRET"))
    assert "SECRET" not in receiver.reason(ValueError("DEMO_SECRET"))


def test_udp_buffer_during_batch(client):
    # 接收循环写库期间先不读取套接字，模拟同一秒四轮 500 点包一起到达。
    with receiver.open_socket(0) as sock, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
        dest = ("127.0.0.1", sock.getsockname()[1])
        for i in range(40):
            sender.sendto(bytes([i]) * 1200, dest)
        store.history().merge({T: {100000 + i: dict.fromkeys(range(60), 1.0) for i in range(500)}})
        assert [sock.recvfrom(1200)[0][0] for _ in range(40)] == list(range(40))


def test_upgrade_installs_receiver():
    windows = Path(__file__).parents[2] / "deploy/windows"
    update = (windows / "update.ps1").read_text(encoding="utf-8-sig")
    common = (windows / "common.ps1").read_text(encoding="utf-8-sig")
    assert update.index("Invoke-Migrate") < update.index("Install-WinccService") < update.index("Start-AppServices")
    assert 'Copy-Item (Join-Path $ToolsDir "$SvcApp.exe") $exe' in common
    assert "Invoke-Native $exe @('install')" in common
    assert "if (-not $hadWincc" in update and "Invoke-WinSW $SvcWincc 'uninstall'" in update


def test_slow_clock_batches_once_per_minute(client, monkeypatch):
    d = Device("M")
    calls = []
    save = d.r.store.merge

    def merge(batches, *args):
        calls.append(batches)
        return save(batches, *args)

    monkeypatch.setattr(d.r.store, "merge", merge)
    for sec in range(60):
        assert d.value(sec, delay=120000)
        d.r.flush(NOW + 120000 + sec * 1000)
    d.r.flush(NOW + 189999)
    assert not calls
    d.r.flush(NOW + 190000)
    assert len(calls) == 1 and len(calls[0][T][d.pid]) == 60


def test_screen_data_is_checked(client, admin_h):
    """画面数值会拼进网页的 SVG：不是数字的一律拒收"""
    url = URL + "/screens"
    good = dict(
        w=1500,
        h=800,
        items=[dict(id="a", type="pump", x=1, y=2.5, w=90, h=80, label_zh="泵", bind=dict(run=1, on=0.5, inv=True))],
        pipes=[dict(id="p", pts=[[0, 0], [10.5, 0]], medium="slurry", thick=8, bind={})],
    )
    made = client.post(url, headers=admin_h, json=dict(name_zh="DEMO", data=good))
    assert made.is_success and made.json()["data"] == good
    bad = '1" onload="x'
    for data in (
        dict(good, w=bad),
        dict(good, items=[dict(good["items"][0], w=bad)]),
        dict(good, items=[dict(good["items"][0], type=bad)]),
        dict(good, items=[dict(good["items"][0], pts=[[bad, 1]])]),
        dict(good, items=[dict(good["items"][0], bind=dict(run=bad))]),
        dict(good, pipes=[dict(good["pipes"][0], pts=[[0, 0, 0]])]),
        dict(good, items={}),
    ):
        assert client.post(url, headers=admin_h, json=dict(name_zh="DEMO", data=data)).status_code == 422, data
    client.delete(url + "/" + str(made.json()["id"]), headers=admin_h)


def test_point_delay_and_retire(client, admin_h):
    d = Device("N")

    def patch(**fields):
        return client.put(URL + "/points", headers=admin_h, json=[dict(id=d.pid, **fields)])

    with SessionLocal() as db:
        p = db.get(WinccPoint, d.pid)
        p.hi = p.lo = 10
        db.commit()
    point = patch(alias="DEMO_N").json()[0]
    assert point["lo_delay"] == point["hi_delay"] == 5 and not point["source_deleted"]
    assert patch(alarm=True).json()["detail"] == "wincc low limit must be below high limit"
    assert patch(alarm=True, hi=None, lo=None).json()["detail"] == "wincc alarm requires a limit"
    for delay in (None, True, 1.5, "1", -1, 3601):
        assert patch(lo_delay=delay).json()["detail"] == "invalid wincc alarm delay"
    assert patch(lo=8, hi=20, alarm=True, lo_delay=0, hi_delay=3600).is_success
    d.r.reload()
    assert d.value(0, 7, flags=1) and d.value(1, 7, flags=2)
    assert not d.r.events
    assert d.value(2, 7)
    assert d.r.events[-1]["duration_s"] == 0

    def alarms(second):
        d.r.tick(NOW + second * 1000)
        return client.get(URL + "/live", headers=admin_h).json()["alarms"]

    key = str(d.pid)
    assert alarms(2)[key] == "lo"
    events = client.get(URL + "/events?limit=10000", headers=admin_h).json()
    assert next(e for e in events if e["point_id"] == d.pid)["duration_s"] == 0
    for fields in (dict(lo=5), dict(alarm=False), dict(active=False)):
        assert patch(**fields).is_success
        d.r.reload()
        assert key not in alarms(3)
        assert patch(active=True, alarm=True, lo=8).is_success
        d.r.reload()
        sec = (d.live["sample"] - NOW) // 1000 + 1
        assert d.value(sec, 7)
        assert alarms(sec)[key] == "lo"
    assert d.value(6, 12)
    url = URL + "/settings"
    cfg = client.get(url, headers=admin_h).json()
    src = next(x for x in cfg["sources"] if x["code"] == d.src)
    cfg["sources"].remove(src)
    saved = client.put(url, headers=admin_h, json=cfg).json()
    assert dict(code="N", name="DEMO_N") in saved["retired_sources"]
    assert client.post(URL + "/sources/N/key", headers=admin_h).status_code == 404
    assert patch(alias="new").status_code == 409
    assert next(p for p in client.get(URL + "/points", headers=admin_h).json() if p["id"] == d.pid)["source_deleted"]
    d.r.reload()
    assert d.src not in d.r.live and d.src not in d.r.store.live()
    assert not d.value(10, 7) and d.pid not in d.r.limits
    assert next(d.r.store.rows("minute", [d.pid], T, T + 60)).n == 7
    with SessionLocal() as db:
        assert db.scalar(select(WinccEvent.id).where(WinccEvent.point_id == d.pid, WinccEvent.kind == "normal"))
    saved["sources"].append(src)
    assert client.put(url, headers=admin_h, json=saved).status_code == 409
    saved["restore_codes"] = ["N"]
    restored = client.put(url, headers=admin_h, json=saved).json()
    assert not next(x for x in restored["sources"] if x["code"] == "N")["has_key"]
    with SessionLocal() as db:
        assert db.get(WinccSource, "N").key_enc is None
    d.r.reload()
    assert not d.value(11, 7)
    assert patch().json()[0]["alias"] == "DEMO_N"


def test_alarm_gap_period_and_reload(client):
    d = Device("O")
    with SessionLocal() as db:
        p = db.get(WinccPoint, d.pid)
        p.lo, p.hi, p.lo_delay, p.hi_delay, p.alarm = 10, 20, 6, 5, True
        db.commit()
    d.r.reload()
    assert d.beat()
    for sec, val in [(0, 9), (5, 9), (6, 10), (7, 9), (9, 21), (15, 21), (16, 21)]:
        assert d.value(sec, val)
    d.r.reload()
    assert d.value(20, 21, quality=0) and not d.r.events
    assert d.value(21, 21)
    assert [(e["kind"], e["duration_s"]) for e in d.r.events] == [("hi", 6)]
    assert d.value(22, 15) and d.value(23, 9)
    assert d.beat(24000, step=10, seq=40)
    assert d.value(30, 9) and d.value(50, 9, quality=0)
    assert d.r.events[-1]["kind"] == "normal"
    assert d.value(60, 9)
    assert d.r.events[-1]["kind"] == "lo" and d.r.events[-1]["duration_s"] == 30
    # 从低限直接跳到高限、没到报警时间又回来：仍要发「恢复正常」
    assert d.value(70, 21) and d.r.live["O"]["alarms"] == {str(d.pid): "lo"}
    assert d.value(71, 15) and d.r.events[-1]["kind"] == "normal"


def test_alarm_bots(client, admin_h, leader_h, monkeypatch):
    url = URL + "/bots"
    assert client.get(url, headers=leader_h).status_code == 403
    cfg = client.get(url, headers=admin_h).json()

    def put(*items):
        return client.put(url, headers=admin_h, json=dict(rev=cfg["rev"], items=items))

    with SessionLocal() as db:
        db.add(WinccSource(code="P", name="DEMO_P", allowed_ip=""))
        db.commit()
    hook = "https://open.feishu.cn/open-apis/bot/v2/hook/DEMO_1234"
    bot = dict(name="DEMO", lang="en", kinds=["limit", "disk"], sources=["P"], url=hook, secret="DEMO_SECRET")
    for invalid in (dict(url=""), dict(url="http://localhost"), dict(kinds=[]), dict(sources=["?"])):
        assert put(bot | invalid).status_code == 422
    assert put(*[bot] * 11).json()["detail"] == "too many wincc bots"
    saved = put(bot)
    assert hook not in saved.text and "DEMO_SECRET" not in saved.text
    assert put(bot).status_code == 409
    cfg = saved.json()
    row = cfg["items"][0]
    assert row["url_hint"] == "…1234" and row["has_secret"]
    test = f"{url}/{row['id']}/test"
    calls = []
    monkeypatch.setattr(feishu, "post_message", lambda *args: calls.append(args))
    assert client.post(test, headers=admin_h).json() == {"ok": True}
    assert calls[0][:2] == (hook, "DEMO_SECRET")
    settings = client.get(URL + "/settings", headers=admin_h).json()
    settings["sources"] = [src for src in settings["sources"] if src["code"] != "P"]
    retired = client.put(URL + "/settings", headers=admin_h, json=settings).json()
    assert dict(code="P", name="DEMO_P") in retired["retired_sources"]
    assert client.get(url, headers=admin_h).json()["items"][0]["sources"] == ["P"]
    cfg = put(row | dict(secret="", enabled=True)).json()
    assert cfg["items"][0]["sources"] == ["P"]
    assert not cfg["items"][0]["has_secret"]
    monkeypatch.setattr(reports, "_enqueue", lambda *a: calls.append(a))
    reports.notify(
        [
            dict(kind="normal", source="P"),
            dict(kind="online", source="P"),
            dict(kind="lo", source="Q"),
            dict(kind="disk", source="MICA"),
            dict(kind="hi", source="P", limit=5, value=6, duration_s=10),
        ],
        dict(alarm_feishu=False),
    )
    assert len(calls) == 2 and calls[-1][1] == (hook, None)
    assert calls[-1][2] == [
        "DEMO_P · Normal",
        "MICA · Less than 15 GB free",
        "DEMO_P: 6.00, above high limit 5.00 for 10 s",
    ]

    def fail(*args):
        raise feishu.FeishuError(hook)

    monkeypatch.setattr(feishu, "post_message", fail)
    response = client.post(test, headers=admin_h)
    assert response.status_code == 502 and response.json()["detail"] == "feishu: delivery failed"
    assert put().json()["items"] == []
    assert client.post(test, headers=admin_h).status_code == 404
    with SessionLocal() as db:
        for entry in db.scalars(select(AuditLog).where(AuditLog.entity == "wincc_bot")):
            assert hook not in str(vars(entry)) and "DEMO_SECRET" not in str(vars(entry))


def test_screen_html(client, admin_h):
    url = URL + "/screens"
    data = dict(items=[dict(type="html", el="node_1", bind=dict(value=7))])
    html = "<div>DEMO_底图</div>"
    for invalid, status in [(None, 422), (7, 422), ("a\0", 422), ("图" * (1024**2) + "!", 413)]:
        r = client.post(url, headers=admin_h, json=dict(data=data, html=invalid))
        assert r.status_code == status
    row = client.post(url, headers=admin_h, json=dict(data=data, html=html)).json()
    assert row["has_html"] and "html" not in row and row["data"] == data
    listing = client.get(url, headers=admin_h).json()
    assert row in listing and all("html" not in item for item in listing)
    path = f"{url}/{row['id']}"
    updated = client.put(path, headers=admin_h, json=dict(data=data, base_version=row["version"])).json()
    assert client.get(path + "/html", headers=admin_h).json() == dict(
        id=row["id"], version=updated["version"], html=html
    )
    changed = client.put(path, headers=admin_h, json=dict(data=data, base_version=updated["version"], html=html+"2"))
    assert changed.json()["has_html"] and "html" not in changed.json()
    cleared = client.put(path, headers=admin_h, json=dict(data=data, base_version=changed.json()["version"], html=""))
    assert not cleared.json()["has_html"]
    assert client.get(path + "/html", headers=admin_h).json()["html"] == ""
    assert client.delete(path, headers=admin_h).is_success
    assert client.get(path + "/html", headers=admin_h).json()["detail"] == "wincc screen not found"
    with SessionLocal() as db:
        for entry in db.scalars(select(AuditLog).where(AuditLog.entity == "wincc_screen")):
            assert html not in str(vars(entry))


def test_bot_queues_independent_and_bounded(monkeypatch):
    from threading import Event

    blocked, release, sent = Event(), Event(), Event()

    def post(config, title, lines):
        if config[0] == "slow":
            blocked.set()
            release.wait(5)
            raise feishu.FeishuError("DEMO")
        sent.set()

    monkeypatch.setattr(reports, "_post", post)
    with receiver.ThreadPoolExecutor(max_workers=2) as pool:
        monkeypatch.setattr(reports, "ALARM_POOL", pool)
        try:
            reports._enqueue(101, ("slow", None), ["first"])
            assert blocked.wait(2)
            for i in range(61):
                reports._enqueue(101, ("slow", None), [str(i)])
            assert len(reports._queues[101]) == 60 and reports._queues[101][0][1] == ["1"]
            reports._enqueue(102, ("fast", None), ["second"])
            assert sent.wait(2)
        finally:
            release.set()
    assert not reports._queues


def test_long_delay_packet_loss_and_notify_failure(client, monkeypatch, caplog):
    d = Device("R")
    with SessionLocal() as db:
        p = db.get(WinccPoint, d.pid)
        p.lo, p.lo_delay, p.alarm = 10, 60, True
        db.commit()
    d.r.reload()
    assert d.beat()
    for sec in range(100):
        if sec != 30:
            assert d.value(sec, 9)
        if sec % 5 == 0:
            d.r.reload()
    assert [(e["at"], e["duration_s"]) for e in d.r.events] == [(NOW + 60000, 60)]
    calls = []

    def fail(events, cfg):
        assert not d.r.events
        calls.extend(e["kind"] for e in events)
        raise RuntimeError("DEMO_PRIVATE")

    monkeypatch.setattr(reports, "notify", fail)
    d.r.tick(NOW + 99000)
    d.r.tick(NOW + 100000)
    with SessionLocal() as db:
        assert db.scalars(select(WinccEvent.kind).where(WinccEvent.point_id == d.pid)).all() == ["lo"]
    monkeypatch.setattr(d.r.store, "cleanup", lambda *args: (True, []))
    d.r.cleanup(NOW)
    d.r.cleanup(NOW)
    assert calls.count("lo") == calls.count("disk") == 1
    assert caplog.text.count("报警通知失败") == 2 and "DEMO_PRIVATE" not in caplog.text


def test_alarm_text():
    point = WinccPoint(name_zh="液位 3", name_sr="Nivo 3", name_en="Level 3", decimals=2, unit="m")
    event = dict(kind="lo", point_id=1, source="A", value=3.0703429984092288, limit=9, duration_s=6)

    def line(lang, **changes):
        return reports._alarm_line(event | changes, lang, {1: point}, {"A": "磨矿"} if lang == "zh" else {})

    assert line("zh") == "磨矿 · 液位 3：3.07 m，低于低限 9.00 m，已持续 6 秒"
    assert line("sr") == "A · Nivo 3: 3,07 m, ispod donje granice 9,00 m, traje 6 s"
    assert line("en") == "A · Level 3: 3.07 m, below low limit 9.00 m for 6 s"
    point.unit = "%"
    assert line("zh", kind="normal", value=10.125) == "磨矿 · 液位 3：10.13%，已恢复正常"
    assert line("zh", kind="online") == "磨矿 · 已恢复连接"
    assert line("sr", kind="offline") == "A · Veza je prekinuta"


def test_diagnostics(client, admin_h, monkeypatch):
    other = Device("W")
    d = Device("Y")
    url = URL + "/sources/diagnostics"
    now = NOW
    monkeypatch.setattr("app.routers.wincc.millis", lambda: now)

    def read(publish=True):
        if publish:
            d.r.tick(now)
        return {s["code"]: s for s in client.get(url, headers=admin_h).json()}

    raw = seal(
        v4.Packet(
            3,
            d.src,
            0,
            NOW,
            5,
            NOW,
            d.version,
            heartbeat=dict(protocol="ua", state="error", error="DEMO OPC", points=1, good=0),
        )
    )
    assert read()["Y"]["reason"] == "opc"
    assert d.r.receive(raw, IP, now)
    now += 1000
    assert not d.r.receive(raw, IP, now)
    row = read()["Y"]
    assert row == dict(
        code="Y", state="opc_error", last_at=NOW, packet_at=now, reason="opc", detail="DEMO OPC", receiver_at=now
    )
    assert read()[other.src]["reason"] == "none"
    now += 16000
    for packet, ip, reason, detail in [
        (b"MWC3", IP, "old", ""),
        (b"MWC4Z" + raw[5:], IP, "code", "Z"),
        (raw, "192.0.2.78", "ip", "192.0.2.78"),
        (
            v4.encode(
                v4.Packet(
                    3, "Y", 0, NOW, 6, NOW, d.version, heartbeat=dict(protocol="ua", state="running", points=1, good=1)
                ),
                v4.Sealer(bytes(32), "Y"),
            ),
            IP,
            "key",
            "",
        ),
    ]:
        now += 1
        assert not d.r.receive(packet, ip, now)
        row = read()["Y"]
        assert (row["reason"], row["detail"]) == (reason, detail)
        assert row["packet_at"] == (now if ip == IP else now - 1)
        assert row["last_at"] == NOW and row["state"] == "offline"
    now += 30001
    assert read(False)["Y"]["reason"] == "receiver"
    assert read()["Y"]["reason"] == "key"
    now += 30000
    assert read()["Y"]["reason"] == "none"
    assert not d.value(500, delay=now - NOW - 500000)
    assert read()["Y"]["reason"] == "clock"
    assert d.value(80, delay=now - NOW - 80000)
    assert not d.r.receive(raw, "192.0.2.78", now)
    assert read()["Y"]["reason"] is None
    now += 16000
    assert read()["Y"]["reason"] == "ip"
    client.post(URL + "/sources/Y/key", headers=admin_h).raise_for_status()
    assert read(False)["Y"]["reason"] == "none"
    d.r.reload()
    assert read()["Y"]["packet_at"] is None
    assert not d.r.receive(raw, IP, now)
    assert read()["Y"]["reason"] == "key"
    with SessionLocal() as db:
        source = db.get(WinccSource, "Y")
        source.allowed_ip = "192.0.2.87"
        db.commit()
        d.r.reload()
        assert read()["Y"]["reason"] == "none"
        source.enabled = False
        source.key_enc = None
        db.commit()
        assert read()["Y"]["reason"] == "disabled"
        source.enabled = True
        db.commit()
        d.r.reload()
        assert not d.r.receive(raw, source.allowed_ip, now)
        row = read()["Y"]
        assert row["reason"] == "no_key" and row["packet_at"] == now
        source.deleted = True
        db.commit()
        assert "Y" not in read()


def test_batch_active_and_history(client, admin_h):
    a = Device("U")
    b = Device("V")
    ids = [a.pid, b.pid]

    def enable(active):
        body = [dict(id=pid, active=active, hi=2, hi_delay=0, alarm=True) for pid in ids]
        rows = client.put(URL + "/points", json=body, headers=admin_h).json()
        assert [p["active"] for p in rows] == [active, active]

    def check_live(active):
        live = client.get(URL + "/live", headers=admin_h).json()
        for pid in ids:
            assert (str(pid) in live["values"]) == active
            assert (str(pid) in live["alarms"]) == active

    a.r = b.r
    enable(True)
    a.r.reload()
    assert a.value(0, 3) and b.value(0, 3)
    a.r.tick(NOW)
    check_live(True)
    enable(False)
    check_live(False)
    a.r.reload()
    assert a.value(5, 3) and b.value(5, 3)
    assert not a.r.events
    a.r.tick(NOW + 71000)
    check_live(False)
    params = dict(points=",".join(map(str, ids)), start=NOW, end=NOW + 6000)
    series = client.get(URL + "/trend", headers=admin_h, params=params).json()["series"]
    assert [s["avg"] for s in series] == [[3, None, None, None, None, None]] * 2
    report = WinccReport(name="DEMO", kind="daily", lang="zh", point_ids=ids)
    with SessionLocal() as db:
        assert reports.preview(db, report, (T, T + 60, "DEMO"))["rows"] == []
        enable(True)
        assert len(reports.preview(db, report, (T, T + 60, "DEMO"))["rows"]) == 2
    a.r.reload()
    assert a.value(72, 3) and b.value(72, 3)
    a.r.tick(NOW + 72000)
    check_live(True)


def test_idle_receiver_heartbeat(client, monkeypatch):
    # 模拟没有可接收来源时的主循环，不开套接字也要续心跳。
    r = receiver.Receiver(NOW)
    r.sources = {}
    r.live = {}
    published = []
    monkeypatch.setattr(r.store, "save_live", published.append)
    monkeypatch.setattr(r, "reload", lambda: None)
    monkeypatch.setattr(r, "cleanup", lambda now: None)
    monkeypatch.setattr(receiver, "Receiver", lambda: r)
    monkeypatch.setattr(receiver.Firewall, "sync", lambda *args: None)
    monkeypatch.setattr(receiver, "millis", iter([NOW, NOW + 5000, NOW + 10000, NOW + 10001]).__next__)

    class Stop:
        def is_set(self):
            return len(published) >= 2

        def wait(self, seconds):
            pass

    receiver.run(Stop())
    assert [item[""]["receiver_at"] for item in published] == [NOW, NOW + 10000]


def test_empty_report_send(client, admin_h, monkeypatch):
    monkeypatch.setattr(feishu, "config", lambda db: ("DEMO_HOOK", None))
    monkeypatch.setattr(feishu, "post_message", lambda *args: pytest.fail("空报表不应发送"))
    with SessionLocal.begin() as db:
        point = WinccPoint(source="B", item_id="DEMO_EMPTY", kind="bool", active=False)
        db.add(point)
        db.flush()
        report = WinccReport(name="空", kind="daily", lang="zh", time="07:30", point_ids=[point.id],
                             enabled=True, feishu=True, ai=False)
        db.add(report)
    try:
        res = client.post(f"{URL}/reports/{report.id}/send", headers=admin_h)
        assert res.status_code == 400 and res.json()["detail"] == "wincc report has no active points"
        for _ in range(2):
            reports.run_due(datetime(2026, 12, 26, 8))
        with SessionLocal() as db:
            logs = db.scalars(select(AuditLog).filter_by(entity="wincc_report", entity_id=str(report.id),
                                                        action="feishu").order_by(AuditLog.id.desc()).limit(2)).all()
            assert [json.loads(x.new_value)["result"] for x in logs] == ["empty", "empty"]
            assert logs[0].user_id is None and logs[1].user_id is not None
    finally:
        with SessionLocal.begin() as db:
            db.delete(db.get(WinccReport, report.id))
