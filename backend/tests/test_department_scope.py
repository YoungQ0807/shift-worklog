"""车间可见范围、跨车间支援和车间停启。"""
from datetime import datetime, timedelta, timezone
from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

import pytest
from openpyxl import load_workbook
from sqlalchemy import event, select

from app import inspection_service, project_service, report_schedule, schedule_service
from app.db import SessionLocal
from app.models import Department, Equipment, InspectionRun, InspectionTemplate, Role, Task, User, Worker
from app.routers import duty

DAY = "2026-11-21"
DATES = {"start": DAY, "end": DAY}
INSPECTION = {"name": "日检", "content": "检查温度", "kind": "daily", "start_date": "2026-11-01"}
READS = ("attendance", "overtime", "overtime/people", "team-shifts/unaffected")


def error(r, status=403, detail="not your department"):
    assert r.status_code == status, r.text
    assert r.json()["detail"] == detail


def created(client, h, path, **body):
    r = client.post("/api/" + path, headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def task(team, **fields):
    return dict(client_id=str(uuid4()), content="查温度", lang="zh", team_id=team, team_chosen=True, **fields)


@pytest.fixture
def site(client, admin_h, leader_h, rollback_case):
    leader = client.get("/api/auth/me", headers=leader_h).json()
    dept = created(client, admin_h, "departments", name_zh="二车间")["id"]
    h = admin_h | {"X-Department": str(dept)}
    team = created(client, h, "teams", name_zh="外班", kind="cycle", pattern=["day"],
                   cycle_start=DAY, is_main=True)["id"]
    with SessionLocal() as db:
        a = Worker(name="本班员工", team_id=leader["team_id"], employee_no="Scope-A", extra={"1": "A"})
        b = Worker(name="外班员工", team_id=team, employee_no="Scope-B", extra={"1": "B"})
        db.add_all([a, b])
        db.commit()
    return SimpleNamespace(dept=dept, h=h, home=leader["team_id"], leader=leader["worker_id"], team=team, a=a.id, b=b.id)


def grant(site, **perms):
    with SessionLocal() as db:
        role = db.get(Role, db.get(Worker, site.leader).role_id)
        role.permissions = role.permissions | perms
        db.commit()


def active(client, site, value):
    r = client.put(f"/api/departments/{site.dept}", headers=site.h, json={"name_zh": "二车间", "is_active": value})
    assert r.status_code == 200, r.text


def support(client, h, worker, team):
    r = client.put("/api/attendance/batch", headers=h, json={
        **DATES, "worker_ids": [worker], "team_id": team, "status": "present", "shift_kind": "day"})
    assert r.status_code == 200, r.text


def test_swap(client, admin_h, leader_h, site):
    support(client, leader_h, site.b, site.home)  # 即使当天已借入，仍以名册车间为准
    swap = dict(DATES, team_a=site.home, team_b=site.team)
    for h in (admin_h, leader_h):
        for path, body in [
            ("attendance/swap", dict(day=DAY, worker_a=site.a, worker_b=site.b)),
            ("team-shifts/swap", swap), ("team-shifts/preview", swap),
            ("team-shifts/confirm", dict(change=swap, revision="old")),
        ]:
            error(client.post("/api/" + path, headers=h, json=body), 400, "swap across departments")


def test_status_retry(client, admin_h, leader_h, site):
    body = {"status": "in_progress", "expect": "not_started"}
    for team, actor in [(site.home, leader_h), (site.team, admin_h)]:
        t = created(client, admin_h, "tasks", **task(team))
        path = f"/api/tasks/{t['id']}/status"
        for _ in range(2):
            assert client.post(path, headers=actor, json=body).status_code == 200
    error(client.post(path, headers=leader_h, json=body), 403, "not your team's task")


def roster(client, h):
    return {w["id"]: w for w in client.get("/api/workers", headers=h).json()}


def test_roster_and_schedule(client, admin_h, leader_h, site):
    people = roster(client, leader_h)
    a, b = people[site.a], people[site.b]
    assert (a["employee_no"], a["extra"]) == ("Scope-A", {"1": "A"})
    assert (b["name"], b["employee_no"], b["extra"]) == ("外班员工", None, {})
    path = f"/api/workers/{site.b}/schedule"
    error(client.get(path, headers=leader_h))
    assert client.get(path, headers=admin_h).status_code == 200
    for perm in ("worker.manage", "worker.assign_role", "worker.account", "worker.schedule", "task.view"):
        grant(site, **{perm: "all"})
        row = roster(client, leader_h)[site.b]
        assert (row["employee_no"], row["extra"]) == ("Scope-B", {"1": "B"})
        assert client.get(path, headers=leader_h).status_code == (200 if perm == "task.view" else 403)
        grant(site, **{perm: "none"})


def test_roster_and_duty_query_count(client, leader_h, site, monkeypatch):
    monkeypatch.setattr(duty, "local_now", lambda: datetime(2026, 11, 21, 9))
    conn = SessionLocal.kw["bind"]

    def counts():
        queries = []

        def track(_conn, _cursor, sql, *_):
            queries.append(sql)

        event.listen(conn, "before_cursor_execute", track)
        try:
            assert client.get("/api/workers", headers=leader_h).status_code == 200
            roster_count = len(queries)
            assert client.get("/api/duty", headers=leader_h).status_code == 200
            return roster_count, len(queries) - roster_count
        finally:
            event.remove(conn, "before_cursor_execute", track)

    before = counts()
    with SessionLocal() as db:
        db.add_all(Worker(name=f"员工{i}", team_id=team) for team in (site.home, site.team) for i in range(10))
        db.commit()
    assert counts() == before


def test_worker_summaries_and_guest_day(client, admin_h, leader_h, site, monkeypatch):
    grant(site, **{"task.create": "dept", "task.edit": "dept"})
    t = created(client, leader_h, "tasks", **task(site.home, lead_worker_id=site.a, worker_ids=[site.b]))
    path = f"/api/workers/{site.b}/day"
    error(client.get(path, headers=leader_h, params={"day": DAY}))
    support(client, leader_h, site.b, site.home)
    day = client.get(path, headers=leader_h, params={"day": DAY}).json()
    assert day["attendance"]["team_id"] == site.home
    error(client.get(path, headers=leader_h, params={"day": "2026-11-22"}))
    grid = client.get("/api/attendance", headers=leader_h, params=dict(DATES, team_id=site.home)).json()
    assert site.b in grid["guest_ids"]
    monkeypatch.setattr(duty, "local_now", lambda: datetime(2026, 11, 21, 9))
    rows = client.get("/api/duty", headers=admin_h).json()["teams"]
    guest = next(w["worker"] for team in rows for w in team["workers"] if w["worker"]["id"] == site.b)
    for w in [t["lead"], t["workers"][0], day["worker"], guest, *grid["workers"]]:
        assert w.get("employee_no") is None and not w.get("extra")


def test_team_reads_and_template(client, leader_h, site, monkeypatch):
    params = dict(DATES, team_id=site.team)
    for path in READS:
        error(client.get("/api/" + path, params=params, headers=leader_h))
        assert client.get("/api/" + path, params=params, headers=site.h).status_code == 200
    monkeypatch.setattr(schedule_service, "local_now", lambda: datetime(2026, 11, 21, 9))
    support(client, site.h, site.leader, site.team)
    other = created(client, site.h, "teams", name_zh="另一班", kind="manual")["id"]
    for path in READS:
        assert client.get("/api/" + path, params=params, headers=leader_h).status_code == 200
        error(client.get("/api/" + path, params=dict(DATES, team_id=other), headers=leader_h))
    grant(site, **{"attendance.edit": "dept", "task.view": "all"})
    url = "/api/attendance/template"
    error(client.get(url, params={"team_id": site.team}, headers=leader_h))
    assert client.get(url, params={"team_id": site.home}, headers=leader_h).status_code == 200
    assert client.get(url, params={"team_id": site.team}, headers=site.h).status_code == 200


def test_people_current_department(client, leader_h, site):
    created(client, site.h, "overtime", day=DAY, shift_kind="day", until="16:00", worker_ids=[site.a, site.b])
    for headers, expected in [(leader_h, site.a), (site.h, site.b)]:
        rows = client.get("/api/overtime/people", params=DATES, headers=headers).json()
        assert {x["worker_id"] for x in rows} & {site.a, site.b} == {expected}


def test_export_worker(client, admin_h, leader_h, site):
    t = created(client, site.h, "tasks", **task(site.team, worker_ids=[site.b]))
    params = dict(start=t["shift_date"], end=t["shift_date"], worker_id=site.b)
    path = "/api/export/tasks"
    error(client.get(path, headers=leader_h, params=params))
    error(client.get(path, headers=leader_h, params=dict(params, team_id=site.home)))
    wb = load_workbook(BytesIO(client.get(path, headers=admin_h, params=params).content))
    tasks, load, attendance = wb.worksheets[:3]
    assert [r[0] for r in tasks.iter_rows(min_row=2, values_only=True)] == [t["id"]]
    assert (load["A2"].value, load["I2"].value) == ("外班员工", 1)
    assert [r[0] for r in attendance.iter_rows(min_row=5, values_only=True) if r[1]] == ["外班员工"]


def test_equipment(client, leader_h, site):
    eid = created(client, site.h, "equipment", code="SCOPE", name={"zh": "泵"})["id"]
    for suffix in ("", "/parts", "/docs"):
        assert client.get(f"/api/equipment/{eid}{suffix}", headers=leader_h).status_code == 200
    paths = [f"/api/equipment-stats/{eid}/{p}" for p in ("timeline", "breakdown")]
    for path in paths:
        error(client.get(path, headers=leader_h))
        assert client.get(path, headers=site.h).status_code == 200
    with SessionLocal() as db:
        db.get(Equipment, eid).department_id = None
        db.commit()
    for path in paths:
        assert client.get(path, headers=leader_h).status_code == 200


def test_inactive_creation_handover_and_history(client, admin_h, site):
    first, second = [created(client, site.h, "tasks", **task(site.team))["id"] for _ in range(2)]
    local = created(client, admin_h, "tasks", **task(site.home))["id"]
    active(client, site, False)
    for path, body in [
        ("tasks", task(site.team)),
        ("tasks", task(site.team, planned_at=(datetime.now(timezone.utc) + timedelta(days=1)).isoformat())),
        ("projects", {"name": "项目", "team_id": site.team}),
        ("projects", {"name": "项目", "team_id": site.home, "subs": [{"content": "检查", "team_id": site.team}]}),
        ("inspections", INSPECTION),
        ("inspections", dict(INSPECTION, assign="fixed", team_id=site.team)),
        ("inspections", dict(INSPECTION, assign="fixed", team_id=site.home,
                             sub_items=[{"content": "检查", "team_id": site.team}])),
        ("handover", {"task_ids": [local], "to_team_id": site.team}),
    ]:
        error(client.post("/api/" + path, headers=site.h, json=body), 409, "department inactive")
    history = client.get("/api/tasks", headers=site.h).json()["items"]
    assert {t["id"] for t in history} == {first, second}
    assert client.post(f"/api/tasks/{first}/status", headers=site.h, json={"status": "done"}).status_code == 200
    r = client.post("/api/handover", headers=admin_h, json={"task_ids": [second], "to_team_id": site.home})
    assert r.status_code == 200 and r.json()[0]["team_id"] == site.home


def test_inactive_auto_handover(client, site):
    target = created(client, site.h, "teams", name_zh="外班中班", kind="cycle", pattern=["middle"],
                     cycle_start=DAY, is_main=True)["id"]
    p = created(client, site.h, "projects", name="交接", team_id=site.team,
                subs=[{"content": "接着做", "team_id": site.team}])
    active(client, site, False)
    error(client.post(f"/api/projects/{p['id']}/subs", headers=site.h,
                      json={"subs": [{"content": "新任务", "team_id": target}]}), 409, "department inactive")
    with SessionLocal() as db:
        now = datetime(2026, 11, 21, 16)
        t = db.get(Task, p["subs"][0]["id"])
        t.shift_date, t.shift_kind = now.date(), "day"
        db.flush()
        received = project_service.auto_handover(db, now)
        assert [x.team_id for x in received if x.source_task_id == t.id] == [target]


def test_inactive_reports_and_login(client, site):
    created(client, site.h, "workers", name="登录人", team_id=site.team)
    for enabled in (True, False, True):
        active(client, site, enabled)
        for params in ({}, {"department_id": site.dept}):
            teams = client.get("/api/auth/teams", params=params).json()
            assert (site.team in {t["id"] for t in teams}) == enabled
        with SessionLocal() as db:
            assert (site.dept in report_schedule.departments_with_teams(db)) == enabled


def test_inspection_resume(client, site, monkeypatch):
    now = datetime(2026, 11, 21, 5, tzinfo=timezone.utc)
    monkeypatch.setattr(inspection_service, "utcnow", lambda: now)
    with SessionLocal() as db:
        for t in db.scalars(select(InspectionTemplate)):
            t.enabled = False  # 隔离同一测试进程里其他文件留下的定期巡查
        db.commit()
    ids = [created(client, site.h, "inspections", **INSPECTION, **target, lead_minutes=30)["id"]
           for target in ({}, {"assign": "fixed", "team_id": site.team})]
    # 别的车间的巡查含一个派往这里的小项目，整次不能只派一半。
    mixed = dict(INSPECTION, assign="fixed", team_id=site.home, sub_items=[
        {"content": "本班"}, {"content": "协作", "team_id": site.team}])
    cross = created(client, site.h, "inspections", **mixed)["id"]
    active(client, site, False)
    now = datetime(2026, 11, 25, 6, 45, tzinfo=timezone.utc)  # 当地 07:45，已过今天 07:30 的派发时间
    assert inspection_service.run_due() == 0
    for iid in [*ids, cross]:
        error(client.post(f"/api/inspections/{iid}/run-now", headers=site.h), 409, "department inactive")
    with SessionLocal() as db:
        assert not db.scalar(select(InspectionRun.id).where(InspectionRun.template_id == cross))
        assert inspection_service.to_local(db.get(InspectionTemplate, cross).next_run_at) > inspection_service.to_local(now)
    assert client.put(f"/api/inspections/{cross}", headers=site.h, json=dict(mixed, enabled=False)).status_code == 200
    active(client, site, True)
    assert inspection_service.run_due() == 0
    with SessionLocal() as db:
        assert not db.scalar(select(InspectionRun.id).where(InspectionRun.template_id.in_(ids)))
        for iid in ids:
            nxt = db.get(InspectionTemplate, iid).next_run_at
            assert inspection_service.to_local(nxt) == datetime(2026, 11, 26, 7, 30)
    now += timedelta(days=1)
    assert inspection_service.run_due() == 2
    assert inspection_service.run_due() == 0


def test_delete_last_active(client, admin_h, rollback_case):
    last = created(client, admin_h, "departments", name_zh="仅剩的在用车间")["id"]
    with SessionLocal() as db:
        for dep in db.scalars(select(Department).where(Department.id != last)):
            dep.is_active = False
        db.commit()
    error(client.delete(f"/api/departments/{last}", headers=admin_h), 409, "keep at least one active department")


def test_export_team_scope_without_team(client, admin_h, leader_h, site):
    """「导出」是本班组、自己又没有班组：拒绝，不能变成导出整个车间。"""
    grant(site, export="team")
    assert client.get("/api/export/tasks", headers=leader_h, params=DATES).status_code == 200
    with SessionLocal() as db:
        db.get(Worker, site.leader).team_id = None
        db.scalar(select(User).where(User.worker_id == site.leader)).team_id = None
        db.commit()
    error(client.get("/api/export/tasks", headers=leader_h, params=DATES), detail="own team only")
