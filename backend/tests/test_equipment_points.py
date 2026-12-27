import pytest
from sqlalchemy import delete, select

from app.db import SessionLocal
from app.models import AuditLog, EquipmentPoint, Role, WinccPoint, WinccSource
from app.routers.equipment_points import code_pattern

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
