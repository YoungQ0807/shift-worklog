"""单位、设备记当前厂，任务等记发生时的厂。"""

import uuid
from datetime import date

import pytest
from sqlalchemy import event, select

from app.db import SessionLocal
from app.models import (
    AiReport, AreaAdmin, CameraTopology, CameraTopologyVersion, Department, Equipment,
    Plant, Project, SpareBalance, SpareMovement, SparePart, Task, Team, TopologyLedger,
    TopologyVersion, WinccBot, WinccOutClient, WinccOutPush, WinccReport, WinccScreen,
    WinccSource, Workshop, utcnow,
)
from app.routers.handover import perform_handover

NAMES = dict(name_zh="测试", name_sr="Test", name_en="Test")
AUTHOR = dict(created_by=1, updated_by=1, source_lang="zh")
PERIOD = dict(start=date.today(), end=date.today(), lang="zh")


@pytest.fixture
def db(rollback_case):
    with SessionLocal(autoflush=True) as session:
        yield session


def plants(db):
    return dict(db.execute(select(Plant.code, Plant.id)).all())


def task(**kw):
    return Task(client_id=str(uuid.uuid4()), origin_team_id=1, shift_date=date.today(), shift_kind="day",
                chain_started_at=utcnow(), recorded_at=utcnow(), **AUTHOR, **kw)


def test_same_flush(db):
    mine = plants(db)["mining"]
    shop = Workshop(id=101, plant="mining", **NAMES)
    dep = Department(id=102, code="D102", workshop_id=101, plant_id=999, **NAMES)
    team = Team(id=103, code="T103", department_id=102, kind="manual", **NAMES)
    t = task(team_id=103)
    eq = Equipment(code="E", department_id=102, plant_id=999, **AUTHOR)
    report = AiReport(team_id=103, **PERIOD)
    db.add_all([t, report, eq, team, dep, shop])
    db.flush()
    assert dep.plant_id == eq.plant_id == t.plant_id == report.plant_id == mine

    # 自增编号也能一起建。
    unit = Department(code="D2", workshop=Workshop(plant="mining", **NAMES), **NAMES)
    project = Project(team=Team(code="T9", department=unit, kind="manual", **NAMES), **AUTHOR)
    db.add(project)
    db.flush()
    assert project.plant_id == unit.plant_id == mine


def test_moves_and_history(db):
    p = plants(db)
    dep = db.get(Department, 1)
    shop = Workshop(plant="mining", **NAMES)
    eq = Equipment(code="A", department_id=dep.id, **AUTHOR)
    other = Equipment(code="B", plant_id=p["market"], **AUTHOR)
    part = SparePart(code="S", department_id=dep.id, **AUTHOR)
    db.add_all([eq, other, shop, part])
    db.flush()
    assert dep.plant_id == eq.plant_id == other.plant_id == p["concentrator"]
    balance = SpareBalance(spare_id=part.id, location="A")
    db.add(balance)
    db.flush()
    move = SpareMovement(department_id=dep.id, client_id="m", group_id="g", spare_id=part.id,
                         balance_id=balance.id, kind="in", quantity=1, before_qty=0, after_qty=1, user_id=1)
    t = task(team_id=1)
    project = Project(team_id=1, **AUTHOR)
    report = AiReport(department_id=dep.id, **PERIOD)
    db.add_all([move, t, project, report])
    db.flush()
    dep.workshop_id = shop.id
    other.department_id = dep.id
    fresh = task(team_id=1)
    db.add(fresh)
    db.flush()
    assert dep.plant_id == eq.plant_id == other.plant_id == fresh.plant_id == p["mining"]

    eid = eq.id
    db.expunge(eq)
    db.expunge(dep)
    shop.plant = "market"
    other.department_id = None
    db.flush()
    assert db.get(Department, 1).plant_id == db.get(Equipment, eid).plant_id == p["market"]
    assert other.plant_id == p["concentrator"]
    db.refresh(other)
    assert other.plant_id == p["concentrator"]
    db.expire(t)
    t.team_id = 1
    project.name_zh = "新名称"
    move.note = "备注"
    report.status = "done"
    db.flush()
    db.expire_all()
    assert move.plant_id == t.plant_id == project.plant_id == report.plant_id == p["concentrator"]
    assert fresh.plant_id == p["mining"]
    db.get(Department, 1).workshop_id = None
    db.flush()
    assert db.get(Equipment, eid).plant_id == p["concentrator"]


def test_team_changes_and_handover(db):
    p = plants(db)
    team = db.get(Team, 2)
    dep = Department(code="D2", workshop=Workshop(plant="mining", **NAMES), **NAMES)
    db.add(dep)
    db.flush()
    team.department_id = dep.id
    src = task(team_id=1)
    t = task(team_id=1)
    project = Project(team_id=1, **AUTHOR)
    reports = [AiReport(team_id=2, **PERIOD), AiReport(department_id=1, team_id=2, **PERIOD), AiReport(**PERIOD)]
    db.add_all([src, t, project, *reports])
    db.flush()
    assert [r.plant_id for r in reports] == [p["mining"], p["concentrator"], None]
    assert t.plant_id == project.plant_id == p["concentrator"]
    t.team_id = project.team_id = 2
    db.flush()
    received, = perform_handover(db, [src], 2, None, "zh", 1)
    assert received.origin_team_id == 1 and received.team_id == 2
    assert src.plant_id == p["concentrator"]
    assert received.plant_id == t.plant_id == project.plant_id == p["mining"]


def test_defaults_and_explicit_plant(db):
    p = plants(db)
    rows = [
        TopologyLedger(id=1, version=1, data={}), TopologyVersion(version=1, data={}, summary={}),
        CameraTopology(id=1, version=1, data={}), CameraTopologyVersion(version=1, data={}, summary={}),
        WinccSource(code="A", name="a", allowed_ip=""), WinccScreen(data={}),
        WinccReport(name="r", kind="daily", time="07:00", lang="zh", point_ids=[]),
        WinccBot(name="b", url_enc="", lang="zh", sources=[], kinds=[]),
        WinccOutClient(name="c", digest="d", hint="h", created_at=0), WinccOutPush(name="p", url_enc=""),
    ]
    explicit = [task(team_id=1, plant_id=p["market"]), AiReport(department_id=1, plant_id=p["market"], **PERIOD),
                WinccScreen(plant_id=p["market"], data={})]
    db.add_all(rows + explicit)
    db.flush()
    assert all(r.plant_id == p["concentrator"] for r in rows)
    assert all(r.plant_id == p["market"] for r in explicit)


def test_delete_plant(client, admin_h, db):
    p = plants(db)
    db.add_all([task(team_id=1, plant_id=p["mining"]), AreaAdmin(plant_id=p["market"], user_id=1)])
    db.commit()
    r = client.delete(f"/api/plants/{p['mining']}", headers=admin_h)
    assert r.status_code == 409 and r.json()["detail"] == "division in use"
    assert client.delete(f"/api/plants/{p['market']}", headers=admin_h).status_code == 204
    assert not db.scalar(select(AreaAdmin.id).where(AreaAdmin.plant_id == p["market"]))
    assert "plant_id" not in client.get("/api/departments").json()["departments"][0]


def test_flush_queries(db):
    queries = []

    def track(_conn, _cursor, sql, *_):
        if sql.lstrip().startswith("SELECT"):
            queries.append(sql)

    conn = db.connection()
    event.listen(conn, "before_cursor_execute", track)
    try:
        db.add(Workshop(**NAMES))
        db.flush()
        assert not queries
        rows = [task(team_id=i % 4 + 1) for i in range(50)]
        db.add_all(rows)
        db.flush()
        assert len(queries) == 1
        queries.clear()
        for row in rows:
            row.content_zh = "改内容"
        db.flush()
        assert not queries
    finally:
        event.remove(conn, "before_cursor_execute", track)
