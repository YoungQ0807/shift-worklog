"""WinCC 故障消息。用真实 V4 包走接收、重启和网页查询。"""

import base64
import json
from dataclasses import replace

import pytest
from sqlalchemy import event, select

from app import secretbox
from app.db import SessionLocal
from app.models import WinccAlarm, WinccAlarmLog, WinccSource
from app.routers import wincc
from app.wincc import faults, receiver, store
from app.wincc import protocol as v4

NOW = 1798290000000
IP = "192.0.2.93"
KEY = bytes(range(32))
URL = "/api/wincc/"
A, B, C, D = (x * 16 for x in "abcd")


def alarm(seq=1, key=A, kind="in", **fields):
    item = dict(
        eid=f"{seq:016x}", key="" if kind == "event" else key, kind=kind, active=kind in ("in", "ack"),
        acked=kind == "ack", at=NOW, since=NOW - 500, sev=900, text="一号泵", src="Pump",
        cond="Hot", cls="Alarm", typ="Temp", area="Čelik",
    )
    return v4.Packet(4, "Z", 0, NOW, seq, NOW + 500000, 0, alarm=item | fields)


def status(seq=1, snap=0, keys=(), **fields):
    item = dict(
        state="running", error="", active=len(keys), snap=snap, part=int(bool(snap)),
        total=int(bool(snap)), keys=list(keys),
    )
    return v4.Packet(5, "Z", 0, NOW, seq, NOW + 500000, 0, alarm_status=item | fields)


def test_protocol():
    send, read = v4.Sealer(KEY, "Z"), v4.Opener(KEY, "Z")
    for p in [alarm(), alarm(kind="event"), status(), status(2, 1, [f"{n:016x}" for n in range(50)])]:
        raw = v4.encode(p, send)
        assert read.open(raw) == p
        data = (p.alarm or p.alarm_status) | {"extension": 7}
        head = v4.HEADER.pack(b"MWC4", p.type, 90, 0, p.session, p.seq, p.sent_ms, 0, 1, 0)
        assert read.open(send.seal(head + json.dumps(data, ensure_ascii=False).encode())) == p
        for version, count in [(1, 1), (0, 0), (0, 2)]:
            head = v4.HEADER.pack(b"MWC4", p.type, 90, 0, p.session, p.seq, p.sent_ms, version, count, 0)
            with pytest.raises(ValueError):
                read.open(send.seal(head + json.dumps(data, ensure_ascii=False).encode()))


@pytest.mark.parametrize("p", [
    alarm(eid="A" * 16), alarm(key=""), alarm(kind="off"), alarm(kind="event", active=True),
    alarm(kind="event", acked=True), alarm(active=1), alarm(acked=None), alarm(sev=True), alarm(sev=0),
    alarm(sev=1001), alarm(at=-1), alarm(at=2**63), alarm(since=False), alarm(since=0.1), alarm(text="a"*301),
    alarm(src="a"*81), alarm(cond=False), alarm(typ="\0"), alarm(area="\ud800"), alarm(cls=0),
    status(state="offline"), status(error="\0"), status(active=True), status(active=-1), status(snap=True),
    status(part=False), status(total=True), status(keys=[A]), status(snap=1, keys=["abc"]),
    status(snap=1, keys=[A, A]), status(snap=1, active=1), status(snap=1, keys=[A], active=0),
    status(snap=1, part=2), status(snap=1, keys=[A]*51), status(snap=1, total=0),
    replace(status(), flags=1), replace(status(), alarm_status={}), replace(alarm(), alarm=[]),
])
def test_reject(p):
    send = v4.Sealer(KEY, "Z")
    with pytest.raises(ValueError):
        v4.encode(p, send)
    head = v4.HEADER.pack(b"MWC4", p.type, 90, p.flags, p.session, p.seq, p.sent_ms, 0, 1, 0)
    data = p.alarm if p.type == 4 else p.alarm_status
    with pytest.raises(ValueError):
        v4.Opener(KEY, "Z").open(send.seal(head + json.dumps(data, separators=(",", ":")).encode()))


@pytest.fixture
def device(rollback_case, monkeypatch):
    with SessionLocal() as db:
        db.add(WinccSource(
            code="Z", name="DEMO_Z", allowed_ip=IP, enabled=True,
            key_enc=secretbox.encrypt(base64.b64encode(KEY).decode()),
        ))
        db.commit()
    monkeypatch.setattr(wincc, "millis", lambda: NOW)
    monkeypatch.setattr(receiver.reports, "notify", lambda *args: None)
    r = receiver.Receiver(NOW)
    yield r
    r.store.remove_live(["Z"])


def send(r, packet, now=NOW):
    return r.receive(v4.encode(packet, v4.Sealer(KEY, "Z")), IP, now)


def current():
    with SessionLocal() as db:
        return {a.key: a for a in db.scalars(select(WinccAlarm).where(WinccAlarm.source == "Z"))}


def history():
    with SessionLocal() as db:
        return db.scalars(select(WinccAlarmLog).where(WinccAlarmLog.source == "Z").order_by(WinccAlarmLog.id)).all()


def test_history_order_replay_and_restart(device):
    r = device
    assert send(r, replace(alarm(2, kind="ack", at=NOW - 1000), flags=1))
    assert send(r, alarm(1))
    assert send(r, alarm(2, text="重复"))
    assert send(r, alarm(3, kind="event"))
    assert send(r, replace(alarm(100, kind="out"), flags=2, session=NOW + 1000))
    assert not history() and not current()
    r.tick(NOW)
    assert current()[A].acked and current()[A].text == "一号泵"
    assert len(history()) == 4 and history()[0].text == "一号泵"
    r = receiver.Receiver(NOW)
    assert send(r, alarm(4, kind="out"))
    r.tick(NOW)
    assert send(r, replace(alarm(1), flags=1))
    assert send(r, replace(alarm(99), session=NOW - 1))
    r.tick(NOW)
    assert current()[A].closed == "out" and len(history()) == 6
    assert send(r, replace(alarm(1, text="重新列出"), session=NOW + 1))
    r.tick(NOW)
    assert current()[A].closed is None and len(history()) == 6


def test_snapshot(device):
    r = device
    for p in [alarm(1), alarm(2, B), status(10, 1, [A], total=2, active=2)]:
        assert send(r, p)
    r.tick(NOW)
    assert all(a.closed is None for a in current().values())
    # 新会话已经有状态，旧会话的最后一片不能再对账。
    assert send(r, replace(status(1), session=NOW + 1))
    assert not send(r, status(11, 1, [D], part=2, total=2, active=2))
    r.tick(NOW)
    assert current()[B].closed is None
    # 分片反序到达，中间来了新事件，以第一片的序号为界。
    for p in [status(12, 1, [D], part=2, total=2, active=2), alarm(11, C),
              status(10, 1, [A], total=2, active=2)]:
        assert send(r, replace(p, session=NOW + 1))
    r.tick(NOW)
    assert {k: v.closed for k, v in current().items()} == {A: None, B: "sync", C: None}
    assert len(history()) == 3
    # 迟到的事件可能是首次见到的 key，也可能在快照里。
    r = receiver.Receiver(NOW)
    for p in [alarm(5, D), alarm(6, B), alarm(7, "e" * 16)]:
        assert send(r, replace(p, session=NOW + 1))
    r.tick(NOW)
    assert {k for k, a in current().items() if not a.closed} == {A, C, D}
    assert send(r, replace(status(14, 2), session=NOW + 1))
    r.tick(NOW)
    assert all(a.closed == "sync" for a in current().values())
    assert len(history()) == 6


def test_snapshot_bounds(device, monkeypatch):
    r = device
    monkeypatch.setattr(faults, "MAX_SNAPSHOTS", 2)
    assert send(r, alarm())
    assert send(r, status(2, 1, [B], total=2, active=2))
    assert send(r, status(3, 2, [B], total=2, active=2))
    assert not send(r, status(4, 3, [B], total=2, active=2))
    r.tick(NOW + faults.SNAPSHOT_MS)
    assert not r.faults.parts
    assert send(r, status(5, 1, [C], total=2, part=2, active=2), NOW + faults.SNAPSHOT_MS)
    r.tick(NOW + faults.SNAPSHOT_MS)
    assert current()[A].closed is None


def test_offline(device, client, admin_h, monkeypatch):
    r = device
    beat = v4.Packet(3, "Z", 0, NOW, 1, NOW, 0, heartbeat=dict(protocol="da", state="running", points=1, good=1))
    assert send(r, beat)
    assert send(r, status(3, state="error", error="AE"), NOW + 20000)
    assert send(r, alarm(), NOW + 20001)
    send(r, status(2), NOW + 30000)
    r.tick(NOW + 30000)
    item = r.live["Z"]
    assert item["last_at"] == item["session_at"] == item["beat_at"] == NOW
    assert item["clock_offset"] == 0 and receiver.state(item, NOW + 30000) == "offline"
    for delta, state in [(50000, "error"), (50001, "offline")]:
        monkeypatch.setattr(wincc, "millis", lambda: NOW + delta)
        f = client.get(URL + "live", headers=admin_h).json()["faults"]
        assert f["total"] == 1 and f["latest"]["key"] == A
        assert f["sources"] == [dict(code="Z", state=state, status_at=NOW + 20000, error="AE")]


def test_batch_retry_limit_and_live(device, client, admin_h, monkeypatch):
    r = device
    monkeypatch.setattr(faults, "MAX_PENDING", 550)
    for n in range(1, 551):
        assert send(r, alarm(n, f"{n:016x}", since=NOW - n, at=NOW + n))
    assert not send(r, alarm(551))
    original = faults._insert

    def fail(db, table, rows):
        if table is WinccAlarm.__table__:
            raise RuntimeError()
        original(db, table, rows)

    with monkeypatch.context() as patch:
        patch.setattr(faults, "_insert", fail)
        r.tick(NOW)
    assert not current() and not history()
    assert r.store.live()["Z"]["receiver_at"] == NOW
    statements = []

    def record(conn, cursor, sql, *args):
        if "INSERT INTO wincc_alarm" in sql:
            statements.append(sql)

    bind = SessionLocal.kw["bind"]
    event.listen(bind, "before_cursor_execute", record)
    try:
        r.tick(NOW + 1000)
    finally:
        event.remove(bind, "before_cursor_execute", record)
    assert 2 <= len(statements) <= 4
    assert len(history()) == 550 and not r.faults.history
    response = client.get(URL + "faults", headers=admin_h).json()
    assert response["total"] == 550 and len(response["items"]) == 500
    latest = response["items"][0]
    assert latest["key"] == f"{1:016x}" and latest["at"] == NOW + 1
    assert set(latest) == set("source key at since sev acked text src cond cls typ area".split())
    assert client.get(URL + "live", headers=admin_h).json()["faults"] == dict(total=550, latest=latest, sources=[])


def test_history_query(device, client, admin_h, leader_h):
    for path in ["faults", "faults/history"]:
        assert client.get(URL + path, headers=leader_h).status_code == 403
    for p in [alarm(1, text="a%bc"), alarm(2, kind="ack", text="A_bc"), alarm(3, kind="event", text="aXbc"),
              alarm(4, kind="out", at=NOW + 1, text="a/bc")]:
        assert send(device, p)
    device.tick(NOW)

    def get(**params):
        return client.get(URL + "faults/history", params=params, headers=admin_h)

    first = get(limit=2, source="Z").json()
    assert first["next"] and [i["kind"] for i in first["items"]] == ["out", "event"]
    assert set(first["items"][0]) == set("id source kind at sev acked text src cond cls typ area".split())
    second = get(limit=2, source="Z", before=first["next"]).json()
    assert second["next"] is None and [i["kind"] for i in second["items"]] == ["ack", "in"]
    for q, kind in [("A%", "in"), ("a_", "ack"), ("/BC", "out")]:
        assert [i["kind"] for i in get(q=q).json()["items"]] == [kind]
    for q in ["čELIK", "HOT", "pUMp", "aLARM", "Temp"]:
        assert len(get(q=q, start=NOW, end=NOW + 1).json()["items"]) == 3
    assert len(get(kind="out", start=NOW + 1).json()["items"]) == 1
    assert not get(source="B").json()["items"]
    for params in [dict(before="abc"), dict(before=f"{2**63}:1"), dict(kind="bad"), dict(limit=0),
                   dict(limit=201), dict(q="\0")]:
        assert get(**params).status_code == 422


def test_settings_rotation_and_delete(device, client, admin_h, monkeypatch):
    r = device
    assert send(r, status(2))
    assert send(r, alarm())
    r.tick(NOW)
    url = URL + "settings"
    cfg = client.get(url, headers=admin_h).json()
    for days in [0, 3651, True]:
        assert client.put(url, headers=admin_h, json=cfg | {"alarm_days": days}).status_code == 422
    cfg = client.put(url, headers=admin_h, json=cfg | {"alarm_days": 30}).json()
    assert cfg.pop("alarm_days") == 30
    cfg = client.put(url, headers=admin_h, json=cfg).json()
    assert cfg["alarm_days"] == 30

    def hidden():
        assert client.get(URL + "faults", headers=admin_h).json()["total"] == 0
        assert client.get(URL + "live", headers=admin_h).json()["faults"] == dict(total=0, latest=None, sources=[])

    for s in cfg["sources"]:
        if s["code"] == "Z":
            s["enabled"] = False
    cfg = client.put(url, headers=admin_h, json=cfg).json()
    hidden()
    for s in cfg["sources"]:
        if s["code"] == "Z":
            s["enabled"] = True
    cfg = client.put(url, headers=admin_h, json=cfg).json()
    key = base64.b64decode(client.post(URL + "sources/Z/key", headers=admin_h).json()["key"])
    hidden()
    r.reload()
    p = replace(alarm(1, B, eid=B), session=NOW - 1)
    assert r.receive(v4.encode(p, v4.Sealer(key, "Z")), IP, NOW)
    r.tick(NOW)
    assert [i["key"] for i in client.get(URL + "faults", headers=admin_h).json()["items"]] == [B]
    cfg["sources"] = [s for s in cfg["sources"] if s["code"] != "Z"]
    assert client.put(url, headers=admin_h, json=cfg).is_success
    hidden()
    r.reload()
    monkeypatch.setattr(r.store, "cleanup", lambda *args: (False, []))
    r.cleanup(NOW)
    assert not current()
    assert len(client.get(URL + "faults/history", headers=admin_h, params=dict(source="Z")).json()["items"]) == 2


def test_cleanup(device, monkeypatch):
    r = device
    monkeypatch.setattr(faults, "DELETE_BATCH", 2)
    monkeypatch.setattr(faults, "MAX_HISTORY", 3)
    monkeypatch.setattr(r.store, "cleanup", lambda *args: (False, []))
    r.cfg["alarm_days"] = 10
    day = store.DAY * 1000
    for i in range(1, 9):
        assert send(r, alarm(i, kind="out", at=NOW - (11 * day if i <= 3 else 0)))
    assert send(r, alarm(9, B))
    r.tick(NOW)
    r.cleanup(NOW + 7 * day)
    assert [row.eid for row in history()] == [f"{i:016x}" for i in (7, 8, 9)]
    assert set(current()) == {A, B}
    r.cleanup(NOW + 10 * day + 1)
    assert not history() and set(current()) == {B}


def test_cleanup_budget(device, monkeypatch):
    r = device
    monkeypatch.setattr(faults, "DELETE_BATCH", 2)
    monkeypatch.setattr(faults, "MAX_BATCHES", 1)
    monkeypatch.setattr(r.store, "cleanup", lambda *args: (False, []))
    for i in range(1, 5):
        assert send(r, alarm(i, kind="event", at=0))
    r.tick(NOW)
    r.cleanup(NOW)
    assert len(history()) == 2
    r.cleanup(NOW)
    assert not history()


def test_simulator():
    from tools.wincc_sim import alarms

    packets = []

    def post(src, typ, **fields):
        p = v4.Packet(typ, src, 0, NOW, len(packets) + 1, NOW, 0, **fields)
        v4.encode(p, v4.Sealer(KEY, src))
        packets.append(p)

    for t in range(61):
        alarms(post, "Z", 0, t)
    assert {p.alarm["kind"] for p in packets if p.alarm} == {"in", "ack", "out", "event"}
    assert [p.alarm_status["snap"] for p in packets if p.alarm_status] == [1, 0, 0, 0, 0, 0, 2]
