"""故障快照的端到端测试。使用虚构点名、独立的历史库和上传目录。"""

from datetime import datetime, timedelta, timezone
from threading import Event
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, text

from app import fault_snapshots as fs
from app import permissions, task_equipment
from app.db import SessionLocal, engine, make_engine
from app.models import (
    AuditLog,
    EquipmentPoint,
    FaultSnapshot,
    Role,
    Task,
    TaskEquipment,
    Team,
    User,
    WinccEvent,
    WinccPoint,
    WinccSource,
    utcnow,
)
from app.wincc import store

from .test_equipment_stats import eq, task

URL = "/api/fault-snapshots"


@pytest.fixture
def case(client, admin_h, leader_h, tmp_path, monkeypatch):
    eid = eq(client, admin_h, "SN-" + uuid4().hex, "模拟设备")
    tid = task(client, leader_h, eid, "fault")["id"]
    pg = engine.dialect.name == "postgresql"
    hist = store.Store(engine if pg else make_engine(f"sqlite:///{tmp_path}/wincc.db"))
    monkeypatch.setattr(store, "history", lambda: hist)
    monkeypatch.setattr(fs.storage_service, "upload_root", lambda: tmp_path)
    with SessionLocal.begin() as db:
        row = db.get(Task, tid)
        at = store.minute_of(int(utcnow().timestamp())) - 3600
        row.start_at = fs.instant(at * 1000)
        db.merge(WinccSource(code="Q", name="模拟", allowed_ip=""))
        point = WinccPoint(source="Q", item_id="DEMO_" + uuid4().hex, kind="bool", name_zh="测试")
        db.add(point)
        db.flush()
        pid = point.id
        db.add(EquipmentPoint(equipment_id=eid, point_id=pid, role="fault"))
    yield hist, eid, tid, pid, at
    fs._pool.submit(lambda: None).result(timeout=10)
    with SessionLocal.begin() as db:
        db.execute(delete(FaultSnapshot).where(FaultSnapshot.root_task_id == tid))
        db.execute(delete(EquipmentPoint).where(EquipmentPoint.point_id == pid))
        db.execute(delete(WinccEvent).where(WinccEvent.point_id == pid))
        db.execute(delete(WinccPoint).where(WinccPoint.id == pid))
        db.execute(delete(WinccSource).where(WinccSource.code == "Q"))
    if pg:
        with engine.begin() as c:
            for table in store.TABLES:
                c.execute(text(f"DELETE FROM wincc.{table} WHERE pid=:pid"), {"pid": pid})
            for table in ("periods", "live"):
                c.execute(text(f"DELETE FROM wincc.{table} WHERE source='Q'"))
    else:
        hist.engine.dispose()


def items(client, h, tid):
    r = client.get(URL, headers=h, params={"task_id": tid})
    assert r.status_code == 200, r.text
    return r.json()["items"]


def trend(client, h, sid, start, precision="sec", maximum=6):
    return client.get(
        f"{URL}/{sid}/data",
        headers=h,
        params={
            "start": start,
            "end": start + (6000 if precision == "sec" else 120000),
            "precision": precision,
            "max": maximum,
        },
    )


def wait():
    fs._pool.submit(lambda: None).result(timeout=10)


def test_merge_and_clock(case, client, admin_h):
    hist, _eid, tid, pid, at = case
    t = at - 3 * 3600 - 60
    hist.save_live({"Q": {"clock_offset": -10800123, "period_ms": 2000}})
    hist.save_period("Q", t, 2)
    hist.merge({t: {pid: {0: 0, 2: 1, 4: None}}})
    fs.run_due()
    (s,) = items(client, admin_h, tid)
    stamp = (at - 60) * 1000 + 123
    assert s["fault_source"] == "signal" and s["fault_at"] == stamp + 2000
    assert s["started_at"] == at * 1000 and s["offset_known"] and s["status"] == "partial"
    assert s["points"][0]["sec_ratio"] == pytest.approx(2 / 5400)
    sid = s["id"]
    assert trend(client, admin_h, sid, stamp).json()["series"][0]["avg"] == [
        0,
        None,
        1,
        None,
        None,
        None,
    ]
    thin = trend(client, admin_h, sid, stamp, maximum=1).json()
    assert thin["step"] == 6000 and thin["series"][0] == {
        "id": pid,
        "gap": 6000,
        "t": [stamp],
        "avg": [0.5],
        "min": [0],
        "max": [1],
    }
    with SessionLocal() as db:
        old = fs.file_path(db.get(FaultSnapshot, sid).path)
    hist.merge({t: {pid: {6: 1.0}}})
    with hist.engine.begin() as c:
        c.execute(text(f"DELETE FROM {hist.prefix}sec WHERE pid=:p"), {"p": pid})
    hist.remove_live(["Q"])
    fs.run_due(fs.instant(s["next_at"] + 1))
    (done,) = items(client, admin_h, tid)
    assert done["status"] == "done" and done["rev"] == s["rev"] and old.is_file()
    assert trend(client, admin_h, sid, stamp).json()["series"][0]["avg"][2] == 1
    assert trend(client, admin_h, sid, stamp, "minute").json()["series"][0]["avg"][0] == pytest.approx(2 / 3)
    with SessionLocal.begin() as db:
        db.get(WinccPoint, pid).active = False
        db.get(WinccSource, "Q").deleted = True
    r = client.post(f"{URL}/{sid}/recapture", headers=admin_h, json={"rev": s["rev"]})
    assert r.json()["busy"]
    wait()
    assert trend(client, admin_h, sid, stamp).json()["series"][0]["avg"][0] == 0


@pytest.mark.parametrize("source", ["task", "alarm", "stop", "signal"])
def test_inference(case, client, admin_h, source):
    hist, _, tid, pid, at = case
    with SessionLocal.begin() as db:
        if source != "task":
            db.add(WinccEvent(kind="hi", source="Q", point_id=pid, at=at * 1000 - 1))
        if source == "stop":
            db.scalar(select(EquipmentPoint).where(EquipmentPoint.point_id == pid)).role = "run"
    if source in ("stop", "signal"):
        v = int(source == "signal")
        hist.merge({at - 60: {pid: {0: 1 - v, 1: v, 3: 1 - v, 4: None, 5: v}}})
    fs.run_due()
    (s,) = items(client, admin_h, tid)
    assert not s["offset_known"] and s["fault_source"] == source
    assert s["fault_at"] == at * 1000 - {"task": 0, "alarm": 1}.get(source, 59000)
    if source == "task":
        assert s["status"] == "empty" and s["points"][0]["minute_ratio"] == 0


def test_chain_and_ignored(case, client, admin_h, leader_h):
    _hist, eid, tid, pid, _at = case
    eid2 = eq(client, admin_h, "SN-" + uuid4().hex, "模拟设备")
    with SessionLocal.begin() as db:
        task_equipment.save(db, db.get(Task, tid), [eid, eid2])
        db.add(EquipmentPoint(equipment_id=eid2, point_id=pid))
    team = next(t["id"] for t in client.get("/api/teams", headers=admin_h).json() if t["code"] == "T2")
    last = client.post(
        "/api/handover", headers=leader_h, json={"task_ids": [tid], "to_team_id": team}
    ).json()[0]["id"]
    fs.run_due()
    rows = items(client, admin_h, last)
    assert {r["equipment"]["id"] for r in rows} == {eid, eid2}
    assert len(rows) == 2 and all(r["task_id"] == tid and r["last_task_id"] == last for r in rows)
    for result, ignored in (("normal", True), ("pending", False)):
        with SessionLocal.begin() as db:
            db.get(TaskEquipment, (last, eid)).result = result
        fs.run_due()
        (a,) = client.get(URL, params={"equipment_id": eid}, headers=admin_h).json()["items"]
        assert a["ignored"] is ignored and len(items(client, admin_h, tid)) == 2
    with SessionLocal.begin() as db:
        db.get(Task, last).status = "discarded"
    fs.run_due()
    assert all(r["ignored"] and not r["can_edit"] for r in items(client, admin_h, tid))


def test_failure_retry(case, client, admin_h, monkeypatch, tmp_path):
    hist, _, tid, pid, at = case
    hist.merge({at: {pid: {0: 1}}})
    with monkeypatch.context() as ctx:
        ctx.setattr(fs.os, "fsync", lambda *_: (_ for _ in ()).throw(OSError()))
        fs.run_due()
    (s,) = items(client, admin_h, tid)
    assert s["status"] == "failed" and not list(tmp_path.rglob("*.tmp"))
    assert not list(tmp_path.rglob("*.bin"))
    fs.run_due(fs.instant(s["next_at"]))
    (s,) = items(client, admin_h, tid)
    assert s["status"] == "partial"
    with SessionLocal.begin() as db:
        row = db.get(FaultSnapshot, s["id"])
        fs.file_path(row.path).unlink()
    assert trend(client, admin_h, s["id"], at * 1000).json()["detail"] == "snapshot data file is missing"
    with pytest.raises(FileNotFoundError):
        fs.file_path("wincc_snapshots/../bad.bin")
    client.post(f"{URL}/{s['id']}/recapture", headers=admin_h, json={"rev": s["rev"]})
    wait()
    assert trend(client, admin_h, s["id"], at * 1000).json()["series"][0]["avg"][0] == 1


def test_permissions(case, client, leader_h, admin_h):
    _hist, eid, tid, _pid, at = case
    fs.run_due()
    (s,) = items(client, admin_h, tid)
    sid = s["id"]
    url = f"{URL}/{sid}"
    with SessionLocal() as db:
        leader = db.scalar(select(Role).where(Role.code == "leader"))
        old = leader.permissions

        def grant(**perms):
            leader.permissions = old | perms
            db.commit()

        try:
            for key in ("wincc.link", "wincc.view", "wincc.snapshot_edit"):
                grant(**{key: "all"})
                assert client.get(URL, headers=leader_h, params={"task_id": tid}).status_code == 403
                assert trend(client, leader_h, sid, at * 1000).status_code == 403
            view = {"wincc.snapshot": "all"}
            edit = view | {"wincc.snapshot_edit": "all"}
            assert not permissions.factory_wide(edit)
            grant(**view)
            assert client.get("/api/wincc/meta", headers=leader_h).status_code == 403
            assert not items(client, leader_h, tid)[0]["can_edit"]
            assert client.post(url + "/recapture", headers=leader_h, json={"rev": 1}).status_code == 403
            grant(**edit)
            assert items(client, leader_h, tid)[0]["can_edit"]
            db.get(Task, tid).status = "done"
            db.commit()
            assert not items(client, leader_h, tid)[0]["can_edit"]
            grant(**edit, **{"task.edit_done": "all"})
            assert items(client, leader_h, tid)[0]["can_edit"]
            # 看任务最低是本班组，移到班长看不到的班组。
            w = permissions.who(db, db.scalar(select(User).where(User.username == "t1_leader1")))
            root = db.get(Task, tid)
            other = db.scalar(select(Team.id).where(Team.id.not_in(w.group)))
            # 首段仍在原班组，末段交给其他班组。
            last = Task(
                client_id=str(uuid4()),
                team_id=other,
                origin_team_id=root.origin_team_id,
                source_task_id=tid,
                shift_date=root.shift_date,
                shift_kind=root.shift_kind,
                source_lang=root.source_lang,
                content_zh=root.content_zh,
                content_sr=root.content_sr,
                content_en=root.content_en,
                recorded_at=utcnow(),
                chain_started_at=root.chain_started_at,
                created_by=root.created_by,
                updated_by=root.updated_by,
                kind="fault",
            )
            root.status = "handed_over"
            db.add(last)
            db.flush()
            task_equipment.save(db, last, [root.equipment_id])
            grant(**edit, **{"task.view": "team"})
            assert items(client, leader_h, tid) == []
            params = {"equipment_id": eid, "roots": str(tid)}
            assert client.get(URL, headers=leader_h, params=params).json()["items"] == []
            assert trend(client, leader_h, sid, at * 1000).status_code == 403
            assert (
                client.put(url, headers=leader_h, json={"rev": 1, "fault_at": at * 1000}).status_code == 403
            )
        finally:
            grant()


def test_manual_while_busy(case, client, admin_h, monkeypatch):
    hist, _, tid, pid, at = case
    hist.merge({at: {pid: {0: 1}}})
    fs.run_due()
    (s,) = items(client, admin_h, tid)
    sid, rev = s["id"], s["rev"]
    url = f"{URL}/{sid}"
    for stamp in (
        at * 1000 - 30 * fs.DAY - 1,
        at * 1000 + fs.DAY + 1,
        fs.ms(utcnow()) + 60000,
    ):
        assert client.put(url, headers=admin_h, json={"rev": rev, "fault_at": stamp}).status_code == 400
    entered, resume = Event(), Event()
    original = fs._write
    calls = []

    def slow(*args):
        calls.append(args[1])
        entered.set()
        assert resume.wait(10)
        return original(*args)

    monkeypatch.setattr(fs, "_write", slow)
    try:
        r = client.post(url + "/recapture", headers=admin_h, json={"rev": rev})
        assert r.json()["busy"] and entered.wait(5)
        assert client.post(url + "/recapture", headers=admin_h, json={"rev": rev}).status_code == 409
        changed = at * 1000 - 56789
        r = client.put(url, headers=admin_h, json={"rev": rev + 1, "fault_at": changed})
        assert r.json()["busy"] and len(calls) == 1
        assert r.json()["file_at"] == at * 1000 and r.json()["fault_at"] == changed
        with SessionLocal() as db:
            previous = db.get(FaultSnapshot, sid).path
    finally:
        resume.set()
    wait()
    (final,) = items(client, admin_h, tid)
    assert not final["busy"] and final["fault_at"] == changed and final["fault_source"] == "manual"
    assert final["file_at"] == changed
    assert final["rev"] == rev + 2 and calls == [at * 1000, changed]
    with SessionLocal() as db:
        row = db.get(FaultSnapshot, sid)
        assert row.path != previous and fs.file_path(previous).exists()
        logs = list(
            db.scalars(
                select(AuditLog)
                .where(AuditLog.entity == "fault_snapshot", AuditLog.entity_id == str(sid))
                .order_by(AuditLog.id)
            )
        )
        assert [(r.action, r.field, r.old_value, r.new_value) for r in logs[-3:]] == [
            ("recapture", None, None, None),
            ("update", "fault_at", fs.instant(at * 1000).isoformat(), fs.instant(changed).isoformat()),
            ("update", "fault_source", "task", "manual"),
        ]


def test_minutes_only_dst(case, client, admin_h):
    hist, eid, tid, pid, _ = case
    # 欧洲夏令时回拨日，两次本地 02:30 在 UTC 上相隔一小时。
    start = datetime(2026, 10, 25, 0, 30, tzinfo=timezone.utc)
    at = int(start.timestamp())
    with SessionLocal.begin() as db:
        db.delete(db.get(EquipmentPoint, (eid, pid)))
        row = db.get(Task, tid)
        row.kind = "inspection"
        row.start_at = row.recorded_at = start
        db.get(TaskEquipment, (tid, eid)).result = "fixed"
    now = start + timedelta(days=60)
    fs.run_due(now)
    assert not items(client, admin_h, tid)
    hist.merge({at: {pid: {0: 0}}, at + 3600: {pid: {0: 1}}})
    with hist.engine.begin() as c:
        c.execute(text(f"DELETE FROM {hist.prefix}sec WHERE pid=:p"), {"p": pid})
    with SessionLocal.begin() as db:
        db.add(EquipmentPoint(equipment_id=eid, point_id=pid))
    fs.run_due(now)
    (s,) = items(client, admin_h, tid)
    assert s["status"] == "done" and s["points"][0]["sec_ratio"] == 0
    assert s["points"][0]["minute_ratio"] == pytest.approx(2 / (8 * 86400))
    for i in range(2):
        assert trend(client, admin_h, s["id"], (at + i * 3600) * 1000, "minute").json()["series"][0][
            "avg"
        ] == [
            i,
            None,
        ]


def test_move_back_after_cleanup(case, client, admin_h):
    hist, _, tid, pid, at = case
    hist.merge({at: {pid: {0: 1.0}}})
    fs.run_due()
    with hist.engine.begin() as c:
        for table in ("sec", "minute"):
            c.execute(text(f"DELETE FROM {hist.prefix}{table} WHERE pid=:p"), {"p": pid})
    for stamp in (at * 1000 - 10 * fs.DAY, at * 1000):
        (s,) = items(client, admin_h, tid)
        r = client.put(f"{URL}/{s['id']}", headers=admin_h, json={"rev": s["rev"], "fault_at": stamp})
        assert r.status_code == 200
        wait()
    assert trend(client, admin_h, s["id"], at * 1000).json()["series"][0]["avg"][0] == 1


def test_equipment_roots(case, client, admin_h, leader_h, monkeypatch):
    _, eid, tid, _, _ = case
    other, excluded = [task(client, leader_h, eid, "fault")["id"] for _ in range(2)]

    def query(**params):
        return client.get(URL, headers=admin_h, params={"equipment_id": eid, "limit": 1} | params)

    try:
        with SessionLocal.begin() as db:
            fs._discover(db, utcnow())
            db.flush()
            row = db.scalar(select(FaultSnapshot).where(FaultSnapshot.root_task_id == tid))
            row.status, row.next_at = "empty", None
            sid = row.id
        roots = f"{tid},{other}"
        assert len(query().json()["items"]) == 1
        assert len(query(limit=10).json()["items"]) == 3
        assert [s["task_id"] for s in query(roots=roots).json()["items"]] == [other]
        assert query(roots=roots, equipment_id=-1).json()["items"] == []
        monkeypatch.setattr(fs, "busy", lambda ident: ident == sid)
        assert {s["task_id"] for s in query(roots=roots).json()["items"]} == {tid, other}
    finally:
        with SessionLocal.begin() as db:
            db.execute(delete(FaultSnapshot).where(FaultSnapshot.root_task_id.in_([other, excluded])))


def test_roots_validation(client, admin_h):
    maximum = ",".join(["1"] * 500)
    for roots in ("", "1,", "1,x", "-1", maximum + ",1"):
        assert client.get(URL, headers=admin_h, params={"equipment_id": 1, "roots": roots}).status_code == 422
    assert client.get(URL, headers=admin_h, params={"equipment_id": 1, "roots": maximum}).status_code == 200
    assert client.get(URL, headers=admin_h, params={"task_id": 1, "roots": "1"}).status_code == 422


def test_bounded_backfill(case, client, admin_h, leader_h, monkeypatch):
    _, eid, tid, _, _ = case
    # 缩小分页，确认最新页之外的记录最终也能找到，每轮最多三份。
    monkeypatch.setattr(fs, "PAGE", 4)
    monkeypatch.setattr(fs, "_task_cursor", None)
    more = [task(client, leader_h, eid, "fault")["id"] for _ in range(5)]
    # 其他用例可能录入了未来的任务。同一时刻按 id 倒序，本例的六条排在最前。
    with SessionLocal.begin() as db:
        latest = db.scalar(select(func.max(Task.recorded_at)))
        for row in db.scalars(select(Task).where(Task.id.in_([tid, *more]))):
            row.recorded_at = latest
    try:
        for expected in (3, 4, 6):
            fs.run_due()
            rows = client.get(URL, headers=admin_h, params={"equipment_id": eid}).json()["items"]
            assert len(rows) == expected
        assert {s["task_id"] for s in rows} == {tid, *more}
    finally:
        with SessionLocal.begin() as db:
            db.execute(delete(FaultSnapshot).where(FaultSnapshot.root_task_id.in_(more)))


def test_multiple_sources(case, client, admin_h):
    hist, eid, tid, pid, at = case
    with SessionLocal.begin() as db:
        point = WinccPoint(source="R", item_id="DEMO_" + uuid4().hex, kind="number")
        db.add(point)
        db.flush()
        second = point.id
        db.add(EquipmentPoint(equipment_id=eid, point_id=second))
        db.add(WinccEvent(kind="lo", source="R", point_id=second, at=at * 1000 + 59000))
    try:
        hist.save_live({"Q": {"clock_offset": -7200000}, "R": {"clock_offset": 60000}})
        hist.merge({at - 7200: {pid: {0: 0.0}}, at + 60: {second: {0: 27.5}}})
        fs.run_due()
        (s,) = items(client, admin_h, tid)
        assert s["fault_source"] == "alarm" and s["fault_at"] == at * 1000 - 1000 and s["offset_known"]
        series = trend(client, admin_h, s["id"], at * 1000).json()["series"]
        assert {r["id"]: r["avg"][0] for r in series} == {pid: 0, second: 27.5}
    finally:
        with SessionLocal.begin() as db:
            db.execute(delete(EquipmentPoint).where(EquipmentPoint.point_id == second))
            db.execute(delete(WinccEvent).where(WinccEvent.point_id == second))
            db.execute(delete(WinccPoint).where(WinccPoint.id == second))
        hist.remove_live(["R"])
        with hist.engine.begin() as c:
            for table in store.TABLES:
                c.execute(text(f"DELETE FROM {hist.prefix}{table} WHERE pid=:p"), {"p": second})


def test_window_gap(case, client, admin_h):
    hist, _, tid, _, at = case
    hist.save_live({"Q": {"clock_offset": 123}})
    hist.save_period("Q", at - 60, 5)
    hist.save_period("Q", at, 1)
    fs.run_due()
    (s,) = items(client, admin_h, tid)
    stamp = at * 1000 - 123
    for offset, gap in [(-6000, 5000), (-1, 5000), (0, 1000)]:
        data = trend(client, admin_h, s["id"], stamp + offset).json()
        assert data["series"][0]["gap"] == gap
    data = trend(client, admin_h, s["id"], stamp - 6000, "minute").json()
    assert data["series"][0]["gap"] == data["step"] == 60000


def test_first_capture_busy(case, client, admin_h):
    _, _, tid, _, _ = case
    now = utcnow()
    with SessionLocal.begin() as db:
        fs._discover(db, now)
    (s,) = items(client, admin_h, tid)
    assert s["busy"]
    assert s["file_at"] is None
    for ignored, attempts, due in [(True, 0, now), (False, 1, now), (False, 0, now + timedelta(hours=1))]:
        with SessionLocal.begin() as db:
            row = db.get(FaultSnapshot, s["id"])
            row.ignored, row.attempts, row.next_at = ignored, attempts, due
        assert not items(client, admin_h, tid)[0]["busy"]


@pytest.mark.parametrize("mode", ["recapture", "correct", "due", "race"])
def test_append_points(case, client, admin_h, mode, monkeypatch):
    hist, eid, tid, pid, at = case
    hist.merge({at: {pid: {0: 1}}})
    fs.run_due()
    (s,) = items(client, admin_h, tid)
    url = f"{URL}/{s['id']}"
    if mode == "race":
        # 定时任务已经拿到旧点表，人工修正先提交，再让旧任务写回。
        entered, resume = Event(), Event()
        capture = fs._capture

        def slow(row, now):
            entered.set()
            assert resume.wait(10)
            return capture(row, now)

        monkeypatch.setattr(fs, "_capture", slow)
        fs.enqueue(s["id"], s["rev"], fs.instant(s["next_at"]))
        assert entered.wait(5)
    with SessionLocal.begin() as db:
        db.get(WinccPoint, pid).name_zh = "已改名"
        link = db.get(EquipmentPoint, (eid, pid))
        if mode == "due":
            db.delete(link)
        else:
            link.role = "run"
        point = WinccPoint(source="R", item_id="DEMO_" + uuid4().hex, kind="number")
        db.add(point)
        db.flush()
        second = point.id
        db.add(EquipmentPoint(equipment_id=eid, point_id=second))
    try:
        hist.save_live({"R": {"period_ms": 5000}})
        hist.merge({at: {second: {0: 42}}})
        if mode == "due":
            fs.run_due(fs.instant(s["next_at"]))
        else:
            body = {"rev": s["rev"]}
            if mode in ("correct", "race"):
                r = client.put(url, headers=admin_h, json=body | {"fault_at": at * 1000 - 1000})
            else:
                r = client.post(url + "/recapture", headers=admin_h, json=body)
            assert [p["id"] for p in r.json()["points"]] == [pid, second]
            if mode == "race":
                # 关联再次解除，人工操作时已纳入的点仍须保留。旧文件暂时没有新点。
                with SessionLocal.begin() as db:
                    db.delete(db.get(EquipmentPoint, (eid, second)))
                prior = trend(client, admin_h, s["id"], at * 1000).json()["series"]
                assert prior[1]["avg"] == [None] * 6
                resume.set()
            wait()
            assert client.post(url + "/recapture", headers=admin_h, json=body).status_code == 409
        (updated,) = items(client, admin_h, tid)
        assert updated["rev"] == s["rev"] + (mode != "due")
        first, added = updated["points"]
        assert first["name"] == s["points"][0]["name"] and first["role"] == "fault"
        assert added["id"] == second and added["sec_ratio"] > 0
        if mode == "correct":
            r = client.put(url, headers=admin_h, json={"rev": updated["rev"], "fault_at": at * 1000})
            assert r.status_code == 200
            wait()
            assert items(client, admin_h, tid)[0]["status"] == "partial"
        if mode == "race":
            assert updated["fault_at"] == at * 1000 - 1000 and updated["status"] == "partial"
        series = trend(client, admin_h, s["id"], at * 1000).json()["series"]
        assert [(v["avg"][0], v["gap"]) for v in series] == [(1, 1000), (42, 5000)]
    finally:
        if mode == "race":
            resume.set()
            wait()
        with SessionLocal.begin() as db:
            db.execute(delete(EquipmentPoint).where(EquipmentPoint.point_id == second))
            db.execute(delete(WinccPoint).where(WinccPoint.id == second))
        hist.remove_live(["R"])
        with hist.engine.begin() as c:
            for table in store.TABLES:
                c.execute(text(f"DELETE FROM {hist.prefix}{table} WHERE pid=:p"), {"p": second})
