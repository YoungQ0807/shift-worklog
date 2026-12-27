import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import perf_counter

import pytest
from sqlalchemy import delete, event, select

from app.db import SessionLocal, begin_sqlite_write, engine
from app.models import AuditLog, Department, Equipment, EquipmentPoint, Role, WinccPoint, WinccSource
from app.equipment_point_match import code_pattern

from .test_equipment_stats import eq


@pytest.fixture
def points():
    """一个在用来源、一个已删除来源；编的位号。"""
    with SessionLocal() as db:
        for code, deleted in (("Y", False), ("Z", True)):
            db.merge(WinccSource(code=code, name="DEMO_" + code, allowed_ip="", deleted=deleted))
        rows = {
            "run": WinccPoint(source="Y", item_id="DEMO_LP07_RUN", kind="bool"),
            "fault": WinccPoint(source="Y", item_id="DEMO_X1", name_zh="LP-7 故障", kind="bool"),
            "amps": WinccPoint(source="Y", item_id="DEMO_LP70_I", unit="A", kind="number"),
            "off": WinccPoint(source="Y", item_id="DEMO_LP07_OFF", kind="bool", active=False),
            "gone": WinccPoint(source="Z", item_id="DEMO_LP07_Z", kind="bool"),
        }
        db.add_all(rows.values())
        db.commit()
        ids = {k: r.id for k, r in rows.items()}
    yield ids
    with SessionLocal() as db:
        db.execute(delete(EquipmentPoint).where(EquipmentPoint.point_id.in_(ids.values())))
        db.execute(delete(WinccPoint).where(WinccPoint.id.in_(ids.values())))
        db.execute(delete(WinccSource).where(WinccSource.code.in_(("Y", "Z"))))
        db.commit()


@pytest.mark.parametrize("code,text,ok", [
    ("P-1", "demo_p1_run", True), ("P-1", "demo.p-01.run", True), ("P-1", "p1run", True), ("P-1", "p 1", True),
    ("P-1", "demo_p10_run", False), ("P-1", "demo_p1a", False), ("P-1", "demo_sp1", False), ("P-1A", "demo_p1a_run", True),
    ("P-1A", "demo_p1ab", False), ("球磨机1", "1#球磨机1运行", True), ("P-1", "磨机p-1泵", True), ("球磨机1", "球磨机1运行", True),
    ("100", "demo_100", True), ("100", "demo_1100", False),
])
def test_code_match(code, text, ok):
    assert bool(code_pattern(code).search(text)) == ok


@pytest.mark.parametrize("code", ["P-1-2", "P-1_2", "P-1.2"])
def test_hierarchical_code(code):
    assert not code_pattern("P-1").search(code)
    assert not code_pattern("P-1").search(code + "_RUN")
    assert code_pattern(code).search(code + "_RUN")


def test_code_too_short():
    assert code_pattern("1") is None and code_pattern("--") is None


def test_link_and_guard(client, admin_h, points):
    eid, other = eq(client, admin_h, "LP-7", "泵"), eq(client, admin_h, "LP-8", "泵")
    url = f"/api/equipment/{eid}/wincc-points"
    part = client.post(f"/api/equipment/{eid}/parts", headers=admin_h, json={"name": {"zh": "电机"}}).json()[0]["id"]
    foreign = client.post(f"/api/equipment/{other}/parts", headers=admin_h, json={"name": {"zh": "电机"}}).json()[0]["id"]
    got = client.get(url, headers=admin_h).json()
    by = {i["id"]: i for i in got["items"]}
    assert points["off"] not in by and points["gone"] not in by
    assert [by[points[k]]["suggested"] for k in ("run", "fault", "amps")] == [True, True, False]
    assert [by[points[k]]["role"] for k in ("run", "fault", "amps")] == ["run", "fault", "other"]
    assert not any(i["linked"] for i in got["items"])

    def put(rev, *items):
        return client.put(url, headers=admin_h, json={"rev": rev, "items": items})

    run = {"point_id": points["run"], "role": "run", "part_id": part}
    amps = {"point_id": points["amps"]}
    for bad in ([amps, amps], [{"point_id": points["off"]}], [{"point_id": points["gone"]}], [{"point_id": 2**30}],
                [amps | {"role": "run"}], [run | {"part_id": foreign}]):
        assert put(got["rev"], *bad).status_code == 400, bad
    saved = put(got["rev"], run, amps)
    assert saved.status_code == 200, saved.text
    assert {i["id"] for i in saved.json()["items"] if i["linked"]} == {points["run"], points["amps"]}
    stale = put(got["rev"])
    assert stale.status_code == 409 and stale.json()["detail"] == "equipment points were changed by someone else"
    seen = client.get(f"/api/equipment/{other}/wincc-points", headers=admin_h).json()["items"]
    assert next(i for i in seen if i["id"] == points["run"])["others"] == ["LP-7"]
    with SessionLocal() as db:
        logs = db.scalars(select(AuditLog).where(AuditLog.entity == "equipment", AuditLog.field == "wincc_points",
                                                 AuditLog.entity_id == str(eid))).all()
        assert len(logs) == 1 and "DEMO_LP07_RUN" in logs[0].new_value and "电机" in logs[0].new_value

    # 部件被测点用着：不能删，能停用；停用后旧关联照样能存
    base = f"/api/equipment/{eid}/parts/{part}"
    assert client.get(f"/api/equipment/{eid}/parts", headers=admin_h).json()[0]["used"]
    assert client.delete(base, headers=admin_h).json()["detail"].startswith("part is linked to wincc points")
    assert client.patch(base, headers=admin_h, json={"is_active": False}).status_code == 200
    with SessionLocal() as db:
        db.get(WinccPoint, points["amps"]).active = False
        db.commit()
    rev = saved.json()["rev"]
    assert put(rev, run, amps).json()["rev"] == rev
    assert client.delete(f"/api/equipment/{eid}", headers=admin_h).json()["detail"].startswith("equipment is linked to wincc points")
    assert put(rev).status_code == 200
    assert client.delete(f"/api/equipment/{eid}", headers=admin_h).status_code == 204


def test_rights(client, admin_h, leader_h, points):
    url = f"/api/equipment/{eq(client, admin_h, 'LP-9', '泵')}/wincc-points"
    with SessionLocal() as db:
        role = db.scalar(select(Role).where(Role.code == "leader"))
        old = role.permissions
        assert old["wincc.link"] == "none"
        try:
            for perms, code in (({}, 403), ({"wincc.view": "all", "wincc.edit": "all"}, 403), ({"wincc.link": "all"}, 200),
                                ({"wincc.link": "all", "equipment.manage": "none"}, 403)):
                role.permissions = old | perms
                db.commit()
                r = client.get(url, headers=leader_h)
                assert r.status_code == code, perms
                body = {"rev": r.json().get("rev", ""), "items": []}
                assert client.put(url, headers=leader_h, json=body).status_code == code
            role.permissions = old | {"wincc.link": "all"}
            db.commit()
            assert client.get("/api/wincc/meta", headers=leader_h).status_code == 403  # 关联测点不等于能看监控页
        finally:
            role.permissions = old
            db.commit()


@pytest.mark.parametrize("text", ["P-10", "P-1A", "P-1-A", "SP-1", "P1ARUN", "P-1-I", "P01_A_RUN"])
def test_other_equipment(text):
    assert not code_pattern("P-1").search(text)


@pytest.mark.parametrize("text", ["DEMO_P01_RUN", "DEMO.P-01.I", "P1RUN", "磨机P-1泵", "1号P-1 运行", "P01_I"])
def test_identifier_boundaries(text):
    assert code_pattern("P-1").search(text)


def test_device_suffix():
    pattern = code_pattern("P-1A")
    assert pattern.search("P1A") and pattern.search("P-1-A")
    assert not pattern.search("P1ARUN")


def test_linear_match():
    start = perf_counter()
    pattern = code_pattern("P-01-" * 5000 + "B")
    assert not pattern.search("P1-" * 20000 + "C")
    assert not code_pattern("P-1").search("P" + "0" * 100000 + "10")
    assert perf_counter() - start < 2


def test_separate_grant(client, admin_h, leader_h):
    presets = client.get("/api/roles/presets", headers=admin_h).json()["wincc"]
    edit = next(p["permissions"] for p in presets if p["key"] == "edit")
    assert edit == {"wincc.view": "all", "wincc.edit": "all", "wincc.link": "none",
                    "wincc.snapshot": "none", "wincc.snapshot_edit": "none"}
    eid = eq(client, admin_h, "LP-跨车间", "泵")
    url = f"/api/equipment/{eid}/wincc-points"
    with SessionLocal() as db:
        dept = Department(code="LINK", name_zh="另一车间", name_sr="Drugi", name_en="Other")
        db.add(dept)
        db.flush()
        equipment = db.get(Equipment, eid)
        role = db.scalar(select(Role).where(Role.code == "leader"))
        original, home = role.permissions, equipment.department_id
        equipment.department_id = dept.id
        try:
            for scope, expected in [("dept", 403), ("all", 200)]:
                role.permissions = original | {"wincc.link": "all", "equipment.manage": scope}
                db.commit()
                result = client.get(url, headers=leader_h)
                assert result.status_code == expected
                body = {"rev": result.json().get("rev", ""), "items": []}
                assert client.put(url, headers=leader_h, json=body).status_code == expected
        finally:
            role.permissions, equipment.department_id = original, home
            db.flush()
            db.delete(dept)
            db.commit()


def test_copy_and_retired_source(client, admin_h, points):
    src, dst = [eq(client, admin_h, code, "泵") for code in ("LP-C1", "LP-C2")]
    base = f"/api/equipment/{src}"
    part = client.post(base + "/parts", headers=admin_h, json={"name": {"zh": "泵体"}}).json()[0]["id"]
    url = base + "/wincc-points"
    item = {"point_id": points["run"], "part_id": part, "role": "run"}
    body = {"rev": client.get(url, headers=admin_h).json()["rev"], "items": [item]}
    assert client.put(url, headers=admin_h, json=body | {"items": [item] * 201}).status_code == 422
    body["rev"] = client.put(url, headers=admin_h, json=body).json()["rev"]
    copied = client.post(f"/api/equipment/{dst}/parts/copy", headers=admin_h, json={"equipment_id": src})
    assert copied.json()[0]["name"]["zh"] == "泵体"
    result = client.get(f"/api/equipment/{dst}/wincc-points", headers=admin_h).json()
    assert not any(i["linked"] for i in result["items"])
    with SessionLocal() as db:
        db.get(WinccSource, "Y").deleted = True
        db.commit()
    saved = client.put(url, headers=admin_h, json=body).json()
    assert saved["rev"] == body["rev"]
    assert [i["usable"] for i in saved["items"] if i["linked"]] == [False]
    body["items"].append({"point_id": points["fault"]})
    assert client.put(url, headers=admin_h, json=body).json()["detail"] == "unknown wincc point"


def _commit_during_request(db, table, request):
    """第一笔事务已经写入。等第二个连接发出锁请求，才提交第一笔。"""
    waiting = Event()

    def observe(conn, cursor, sql, params, context, many):
        if engine.dialect.name == "sqlite":
            if sql == "BEGIN IMMEDIATE":
                waiting.set()
        elif f"FROM {table} " in " ".join(sql.split()) and "FOR " in sql:
            waiting.set()

    event.listen(engine, "before_cursor_execute", observe)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(request)
            try:
                assert waiting.wait(3)
                assert not future.done()
            finally:
                db.commit()
            return future.result(timeout=5)
    finally:
        event.remove(engine, "before_cursor_execute", observe)


@pytest.mark.parametrize("source", [False, True])
def test_retire_during_link(client, admin_h, points, source):
    eid = eq(client, admin_h, f"LP-R{int(source)}", "泵")
    url = f"/api/equipment/{eid}/wincc-points"
    body = {"rev": client.get(url, headers=admin_h).json()["rev"], "items": [{"point_id": points["run"]}]}
    with SessionLocal() as db:
        begin_sqlite_write(db)
        if source:
            db.get(WinccSource, "Y", with_for_update=True).deleted = True
        else:
            db.get(WinccPoint, points["run"], with_for_update=True).active = False
        db.flush()
        result = _commit_during_request(db, "wincc_sources" if source else "wincc_points",
                                        lambda: client.put(url, headers=admin_h, json=body))
        assert result.status_code == 400 and result.json()["detail"] == "unknown wincc point"
        assert db.get(EquipmentPoint, (eid, points["run"])) is None


@pytest.mark.parametrize("part", [False, True])
def test_link_during_delete(client, admin_h, points, part):
    eid = eq(client, admin_h, f"LP-D{int(part)}", "泵")
    url = f"/api/equipment/{eid}"
    pid = None
    if part:
        pid = client.post(url + "/parts", headers=admin_h, json={"name": {"zh": "电机"}}).json()[0]["id"]
        url += f"/parts/{pid}"
    with SessionLocal() as db:
        begin_sqlite_write(db)
        db.get(Equipment, eid, with_for_update=True)
        db.add(EquipmentPoint(equipment_id=eid, part_id=pid, point_id=points["run"]))
        db.flush()
        result = _commit_during_request(db, "equipment", lambda: client.delete(url, headers=admin_h))
        assert result.status_code == 409
        assert result.json()["detail"] == ("part is linked to wincc points; deactivate it instead" if part else
                                           "equipment is linked to wincc points; unlink them first")


def test_audit_only_changes(client, admin_h, points):
    eid = eq(client, admin_h, "LP-AUDIT", "泵")
    url = f"/api/equipment/{eid}/wincc-points"
    run = {"point_id": points["run"], "role": "run"}
    body = {"rev": client.get(url, headers=admin_h).json()["rev"], "items": [run, {"point_id": points["amps"]}]}
    body["rev"] = client.put(url, headers=admin_h, json=body).json()["rev"]
    assert client.put(url, headers=admin_h, json=body).status_code == 200
    run["role"] = "other"
    assert client.put(url, headers=admin_h, json=body).status_code == 200
    with SessionLocal() as db:
        logs = db.scalars(select(AuditLog).where(AuditLog.entity == "equipment", AuditLog.field == "wincc_points",
                                                 AuditLog.entity_id == str(eid)).order_by(AuditLog.id)).all()
        assert len(logs) == 2
        assert json.loads(logs[-1].old_value) == [{"point": "Y:DEMO_LP07_RUN", "role": "run", "part": None}]
        assert json.loads(logs[-1].new_value) == [{"point": "Y:DEMO_LP07_RUN", "role": "other", "part": None}]
