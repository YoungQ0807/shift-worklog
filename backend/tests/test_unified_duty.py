"""统一规则（用户 2026-11-30 定的，app/roster.py）：
  - 能选的人 = 这个班次本车间所有在岗的人，不分班组（午休的「休息中」、时间段跨进这个班的也算）
  - 录任务归录入时正在进行的那个班；录的人的班组不上这个班 → 交给这个班的主班组；下班 2 小时内补录 → 刚结束的班
  - 预订归计划开工那个班；班长和在班能新建任务的人也能用「到时在班的主班组」
  - 这个班在岗的人也算这个班那一组（能看 / 操作这个班的任务，按角色权限）
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from app import schedule_service
from app.config import get_settings
from app.db import SessionLocal
from app.models import Role, User, Worker
from app.permissions import MEMBER_PERMS
from app import task_service
from app.routers import duty as duty_router, tasks as tasks_router
from app.schedule_service import load_schedule
from app.security import hash_password
from .conftest import login

D = datetime(2031, 3, 5).date()  # 一个普通的周三：夜 1 班、白 3 班（+ 常白班合并）、中 4 班


@pytest.fixture
def at(monkeypatch):
    """把「现在」设成 D 那天的某个钟点（本地时间）。"""
    def set_(h):
        local = datetime.combine(D, datetime.min.time()) + timedelta(hours=h)
        utc = local.replace(tzinfo=get_settings().tz).astimezone(timezone.utc)
        for m in (schedule_service, tasks_router, duty_router):
            monkeypatch.setattr(m, "local_now", lambda: local)
        for m in (tasks_router, task_service):
            monkeypatch.setattr(m, "utcnow", lambda: utc)
        return local
    return set_


def _sched():
    with SessionLocal() as db:
        return load_schedule(db)


def _person(client, admin_h, team_id, name, pattern=None, perms=None):
    """名册里加一个人（可带个人循环），开一个能登录的账号；perms = 角色权限（默认成员 + 新建任务本班组）。"""
    w = client.post("/api/workers", headers=admin_h, json={"name": name, "team_id": team_id}).json()
    if pattern:
        start = D - timedelta(days=3)
        r = client.put(f"/api/workers/{w['id']}/schedule", headers=admin_h, json={
            "effective_from": str(start), "team_id": team_id, "personal": True, "pattern": [pattern] * 7,
            "cycle_start": str(start)})
        assert r.status_code == 200, r.text
    user = f"u_{uuid4().hex[:8]}"
    with SessionLocal() as db:
        role = Role(code=f"r_{uuid4().hex[:8]}", name_zh=name, name_sr=name, name_en=name,
                    permissions=perms or (MEMBER_PERMS | {"task.create": "team"}), login_mode="password")
        db.add(role)
        db.flush()
        worker = db.get(Worker, w["id"])
        worker.role_id = role.id
        acc = db.scalar(select(User).where(User.worker_id == w["id"]))
        if acc is None:
            acc = User(worker_id=w["id"], role="staff", full_name=name)
            db.add(acc)
        acc.username, acc.password_hash, acc.must_change_password = user, hash_password("pass1234"), False
        db.commit()
    return w["id"], login(client, user, "pass1234")


def _new_task(client, h, **fields):
    return client.post("/api/tasks", headers=h, json={"client_id": str(uuid4()), "lang": "en", "content": "x", **fields})


def test_cross_shift_member_records_into_current_shift(client, admin_h, at):
    """常白班的成员 06:00-18:00：16:00（中班）录的任务归中班的主班组，能选中班在岗的人；06:30 归夜班。"""
    s = _sched()
    day_team = next(t for t in s.teams if not t.is_main and s.is_on(t, D, "day"))  # 常白班
    mid = s.main_team_on(D, "middle", day_team.dept)
    night = s.main_team_on(D, "night", day_team.dept)
    me, h = _person(client, admin_h, day_team.id, "Long Day", "06:00-18:00")
    colleague, _ = _person(client, admin_h, mid.id, "Mid Colleague")

    at(16)
    assert client.get("/api/duty", headers=h).json()["can_add"]  # 首页中班卡片上能加任务
    a = client.get("/api/assignable", headers=h, params={"team_id": day_team.id}).json()
    assert (a["team_id"], a["shift_kind"]) == (mid.id, "middle")
    assert {me, colleague} <= set(a["worker_ids"])
    r = _new_task(client, h, lead_worker_id=colleague)
    assert r.status_code == 201, r.text
    t = r.json()
    assert (t["team_id"], t["shift_date"], t["shift_kind"]) == (mid.id, str(D), "middle")
    # 他此刻在中班：算中班那一组，能看到这条任务（成员默认「看任务」= 本班组）
    assert client.get(f"/api/tasks/{t['id']}", headers=h).status_code == 200

    at(6.5)
    r = _new_task(client, h)
    assert (r.json()["team_id"], r.json()["shift_kind"]) == (night.id, "night")

    at(10)  # 回到白班：中班那条不是他这一组的了
    assert client.get(f"/api/tasks/{t['id']}", headers=h).status_code == 403


def test_late_entry_goes_to_ended_shift(client, admin_h, at):
    """白班的人下班后 2 小时内补录 → 刚结束的白班，选白班的人。"""
    s = _sched()
    day = s.main_team_on(D, "day")
    me, h = _person(client, admin_h, day.id, "Late Writer")
    at(16)
    a = client.get("/api/assignable", headers=h, params={"team_id": day.id}).json()
    assert (a["team_id"], a["shift_kind"]) == (day.id, "day") and me in a["worker_ids"]
    r = _new_task(client, h, lead_worker_id=me)
    assert r.status_code == 201, r.text
    assert (r.json()["team_id"], r.json()["shift_kind"]) == (day.id, "day")


def test_lunch_break_still_assignable_and_dept_wide(client, admin_h, at):
    """午休（休息中）的人照样能选；同一班次别的班组在岗的人也能选，不分班组。"""
    s = _sched()
    day = s.main_team_on(D, "day")
    other = next(t for t in s.teams if not t.is_main and s.is_on(t, D, "day"))
    split, _ = _person(client, admin_h, other.id, "Lunch Break", "07:00-12:00,14:00-17:00")
    _leader, h = _person(client, admin_h, day.id, "Day Leader X")
    at(13)
    ids = client.get("/api/assignable", headers=h, params={"team_id": day.id}).json()["worker_ids"]
    assert split in ids
    with SessionLocal() as db:  # 从常白班那边看也是同一批人
        sch = load_schedule(db)
        assert task_service.assignable_ids(db, sch, day.id, D, "day") == task_service.assignable_ids(db, sch, other.id, D, "day")


def test_booking_own_later_part_goes_to_that_shift(client, admin_h, at):
    """常白班的人（07-12、14-19）白班时预订 16:00 的任务（他中班那段）：归当天中班的主班组，能选中班在岗的人（含他自己）。
    以前会归到第二天的白班。"""
    s = _sched()
    day_team = next(t for t in s.teams if not t.is_main and s.is_on(t, D, "day"))
    mid = s.main_team_on(D, "middle", day_team.dept)
    me, h = _person(client, admin_h, day_team.id, "Booker", "07:00-12:00,14:00-19:00")
    at(9)
    plan = (datetime.combine(D, datetime.min.time()) + timedelta(hours=16)).replace(tzinfo=get_settings().tz)
    p = client.get("/api/tasks/plan-preview", headers=h, params={"at": plan.isoformat(), "team_id": day_team.id}).json()
    assert (p["team_id"], p["shift_date"], p["shift_kind"]) == (mid.id, str(D), "middle")
    a = client.get("/api/assignable", headers=h, params={"at": plan.isoformat(), "team_id": day_team.id}).json()
    assert me in a["worker_ids"]
    r = _new_task(client, h, planned_at=plan.isoformat(), team_id=day_team.id, lead_worker_id=me)
    assert r.status_code == 201, r.text
    assert (r.json()["team_id"], r.json()["shift_kind"]) == (mid.id, "middle")


def test_member_without_create_cannot_auto_book(client, admin_h, at):
    s = _sched()
    _me, h = _person(client, admin_h, s.main_team_on(D, "day").id, "Plain Member", perms=dict(MEMBER_PERMS))
    at(9)
    plan = (datetime.combine(D, datetime.min.time()) + timedelta(days=2)).replace(tzinfo=get_settings().tz)
    assert _new_task(client, h, planned_at=plan.isoformat(), plan_auto=True).status_code == 403
