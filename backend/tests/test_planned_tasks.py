from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from app import task_service
from app.config import get_settings
from app.db import SessionLocal
from app.models import Role, TeamShiftOverride, User, Worker
from app.routers import duty, handover, tasks
from app.schedule_service import load_schedule
from app.security import hash_password
from app.shifts import Schedule
from app.task_plan_service import activate_due
from .conftest import login


@pytest.fixture
def clock(client, monkeypatch):
    now = [datetime(2027, 1, 13, 13, tzinfo=timezone.utc)]

    def local_now():
        return now[0].astimezone(get_settings().tz).replace(tzinfo=None)

    for module in (tasks, handover, duty):
        monkeypatch.setattr(module, "utcnow", lambda: now[0])
        monkeypatch.setattr(module, "local_now", local_now)
    monkeypatch.setattr(task_service, "utcnow", lambda: now[0])
    return now


def create(client, headers, at, **fields):
    return client.post("/api/tasks", headers=headers, json={
        "client_id": str(uuid4()), "lang": "en", "content": "Booked maintenance",
        "planned_at": at.isoformat(), **fields,
    })


def preview(client, headers, at, **fields):
    response = client.get("/api/tasks/plan-preview", headers=headers, params={"at": at.isoformat(), **fields})
    assert response.status_code == 200, response.text
    return response.json()


def test_visibility_and_late_start(client, admin_h, clock):
    at = clock[0] + timedelta(hours=2)
    team = preview(client, admin_h, at)["team_id"]
    before = client.get("/api/duty?which=next", headers=admin_h).json()["planned_count"]
    response = create(client, admin_h, at, team_id=team)
    assert response.status_code == 201, response.text
    item = response.json()
    tid = item["id"]
    assert datetime.fromisoformat(item["visible_from"]) == at - timedelta(minutes=30)
    assert datetime.fromisoformat(item["recorded_at"]) == clock[0]
    assert client.get("/api/duty?which=next", headers=admin_h).json()["planned_count"] == before + 1

    def board():
        return client.get("/api/board", params={"team_id": team}, headers=admin_h).json()

    result = board()
    assert tid not in {t["id"] for t in result["todo"]}
    assert tid in {t["id"] for t in result["planned"]}
    clock[0] = at - timedelta(minutes=30)
    result = board()
    assert tid not in {t["id"] for t in result["planned"]}
    visible = next(t for t in result["todo"] if t["id"] == tid)
    assert not visible["late_start"] and not visible["overdue"]
    clock[0] = at
    late = board()["todo"][0]
    assert late["id"] == tid and late["late_start"] and late["overdue"]
    assert tid in {t["id"] for t in client.get("/api/overdue", headers=admin_h).json()}
    client.post(f"/api/tasks/{tid}/status", headers=admin_h, json={"status": "done"})


def test_fixed_team_off_duty_and_preview(client, admin_h, clock):
    at = clock[0] + timedelta(hours=26)
    auto = preview(client, admin_h, at)
    assert auto["team_id"] and auto["on_duty"] and auto["note_code"] is None
    with SessionLocal() as db:
        sched = load_schedule(db)
        main = sched.team(auto["team_id"])
        day, kind = sched.shift_at(tasks.local_now() + timedelta(hours=26))
        off = next(t for t in sched.teams if t.is_main and t.dept == main.dept and not sched.is_on(t, day, kind))
        next_day, next_kind = sched.next_shift_of_team(off, day, kind)
    fixed = preview(client, admin_h, at, team_id=off.id)
    assert fixed == {"team_id": off.id, "shift_date": next_day.isoformat(), "shift_kind": next_kind,
                     "on_duty": False, "note_code": None}
    response = create(client, admin_h, at, team_id=off.id, lead_minutes=0)
    assert response.status_code == 201, response.text
    item = response.json()
    assert (item["shift_date"], item["shift_kind"]) == (fixed["shift_date"], fixed["shift_kind"])
    assert item["visible_from"] == item["chain_started_at"]


def test_auto_permissions_and_participants(client, admin_h, leader_h, clock):
    at = clock[0] + timedelta(days=3)
    # 班长（新建范围是本班组）也能用「到时在班的主班组」（2026-11-30 起），只是不能先选人
    assert create(client, leader_h, at, plan_auto=True, lead_worker_id=1).status_code == 400
    r = create(client, leader_h, at, plan_auto=True)
    assert r.status_code == 201, r.text
    assert r.json()["plan_auto"]
    assert client.get("/api/tasks/plan-preview", headers=leader_h, params={"at": at.isoformat()}).status_code == 200
    team_id = preview(client, admin_h, at)["team_id"]
    with SessionLocal() as db:
        role = db.scalar(select(Role).where(Role.code == "dept_admin"))
        team = load_schedule(db).team(team_id)
        worker = Worker(name="Booking Manager", department_id=team.dept, role_id=role.id)
        db.add(worker)
        db.flush()
        db.add(User(username="booking_manager", password_hash=hash_password("booking123"),
                    full_name=worker.name, role="staff", worker_id=worker.id))
        db.commit()
        worker_id = worker.id
    manager = login(client, "booking_manager", "booking123")
    assert create(client, manager, at, plan_auto=True, worker_ids=[worker_id]).status_code == 400
    assert create(client, manager, at, plan_auto=True, lead_worker_id=worker_id).status_code == 400
    response = create(client, manager, at, plan_auto=True)
    assert response.status_code == 201, response.text
    assert response.json()["plan_auto"]


def test_activation_reassigns_using_overrides(client, admin_h, clock):
    at = clock[0] + timedelta(hours=3)
    response = create(client, admin_h, at, plan_auto=True)
    assert response.status_code == 201, response.text
    item = response.json()
    with SessionLocal() as db:
        sched = load_schedule(db)
        old = sched.team(item["team_id"])
        alternate = next(t for t in sched.teams if t.is_main and t.dept == old.dept and t.id != old.id)
        admin_id = db.scalar(select(User.id).where(User.username == "admin"))
        day = date.fromisoformat(item["shift_date"])
        overrides = [
            TeamShiftOverride(team_id=old.id, day=day, shift_kind="off", created_by=admin_id),
            TeamShiftOverride(team_id=alternate.id, day=day, shift_kind=item["shift_kind"], created_by=admin_id),
        ]
        db.add_all(overrides)
        db.commit()
        try:
            clock[0] = datetime.fromisoformat(item["visible_from"])
            assert activate_due(db, clock[0]) == 1
            db.commit()
            assert activate_due(db, clock[0]) == 0
            result = client.get(f"/api/tasks/{item['id']}", headers=admin_h).json()
            assert result["team_id"] == result["origin_team_id"] == alternate.id
            assert not result["plan_auto"]
            history = client.get(f"/api/tasks/{item['id']}/history", headers=admin_h).json()
            assert any(h["action"] == "auto_update" and h["user_id"] is None for h in history)
        finally:
            db.execute(delete(TeamShiftOverride).where(TeamShiftOverride.id.in_([o.id for o in overrides])))
            db.commit()


def test_edit_cancel_and_invalid_task_states(client, admin_h, clock):
    at = clock[0] + timedelta(hours=2)
    team = preview(client, admin_h, at)["team_id"]
    response = create(client, admin_h, at, team_id=team)
    assert response.status_code == 201, response.text
    item = response.json()
    path = f"/api/tasks/{item['id']}"
    moved = at + timedelta(days=1)
    plan = {"planned_at": moved.isoformat()}
    edited = client.patch(path, headers=admin_h, json=plan | {"lead_minutes": 45})
    assert edited.status_code == 200, edited.text
    assert datetime.fromisoformat(edited.json()["chain_started_at"]) == moved
    assert datetime.fromisoformat(edited.json()["visible_from"]) == moved - timedelta(minutes=45)
    cancelled = client.patch(path, headers=admin_h, json={"planned_at": None})
    assert cancelled.status_code == 200, cancelled.text
    normal = cancelled.json()
    assert normal["visible_from"] is None and normal["chain_started_at"] == item["recorded_at"]
    with SessionLocal() as db:
        sched = load_schedule(db)
        day, kind = sched.recording_slot(sched.team(team), tasks.local_now())
        other = next(t.id for t in sched.teams if t.id != team)
    assert (normal["shift_date"], normal["shift_kind"]) == (day.isoformat(), kind)
    assert client.post(path + "/status", headers=admin_h, json={"status": "in_progress"}).status_code == 200
    assert client.patch(path, headers=admin_h, json=plan).status_code == 400
    transferred = client.post("/api/handover", headers=admin_h, json={"task_ids": [item["id"]], "to_team_id": other})
    assert transferred.status_code == 200, transferred.text
    assert client.patch(path, headers=admin_h, json=plan).status_code == 400
    assert client.patch(f"/api/tasks/{transferred.json()[0]['id']}", headers=admin_h, json=plan).status_code == 400


def test_auto_booking_without_main_team(client, admin_h, clock, monkeypatch):
    at = clock[0] + timedelta(minutes=45)
    response = create(client, admin_h, at, plan_auto=True)
    assert response.status_code == 201, response.text
    item = response.json()
    monkeypatch.setattr(Schedule, "main_team_on", lambda *_args, **_kwargs: None)
    slot = preview(client, admin_h, at)
    assert slot["team_id"] is None and slot["note_code"] == "no_main_team"
    assert create(client, admin_h, at, plan_auto=True).status_code == 400
    with SessionLocal() as db:
        assert activate_due(db, at - timedelta(minutes=30)) == 1
        db.commit()
    updated = client.get(f"/api/tasks/{item['id']}", headers=admin_h).json()
    assert updated["team_id"] == item["team_id"]
    assert not updated["plan_auto"]


@pytest.mark.parametrize("days", [-1, 61])
def test_booking_time_bounds(client, admin_h, clock, days):
    assert create(client, admin_h, clock[0] + timedelta(days=days), plan_auto=True).status_code == 400
