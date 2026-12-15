"""Paused work and continuation edges reuse the handover chain."""

import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app import project_service, schedule_service, task_service
from app.db import SessionLocal
from app.models import AuditLog, Task, TaskHandover, utcnow
from app.routers import duty, handover, tasks
from app.routers.export import build_workbook
from app.task_service import to_utc

from .conftest import login


@pytest.fixture
def clock(monkeypatch):
    # Demo schedule: T1 is on the day shift and T4 worked the preceding night.
    now = datetime(2026, 11, 21, 12)
    for module in (schedule_service, duty, handover, tasks):
        monkeypatch.setattr(module, "local_now", lambda: now)
    for module in (task_service, handover, tasks):
        monkeypatch.setattr(module, "utcnow", lambda: to_utc(now))
    return now


@pytest.fixture
def teams(client, admin_h):
    return {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}


def make(client, headers, team, **fields):
    response = client.post("/api/tasks", headers=headers, json={
        "client_id": str(uuid.uuid4()), "content": "Multi-day maintenance", "lang": "en", "team_id": team,
    } | fields)
    assert response.status_code == 201, response.text
    return response.json()


def post(client, headers, task, endpoint, **fields):
    return client.post(f"/api/tasks/{task['id']}/{endpoint}", headers=headers, json=fields)


def get(client, headers, task, suffix=""):
    response = client.get(f"/api/tasks/{task['id']}{suffix}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def instant(value):
    return datetime.fromisoformat(value)


def test_pause_validation_resume_and_audit(client, admin_h, teams, clock):
    start = to_utc(clock - timedelta(hours=4))
    task = make(client, admin_h, teams["T4"], status="in_progress", start_at=start.isoformat())
    leader = login(client, "t1_leader1", "t1_leader1")
    assert post(client, leader, task, "pause").status_code == 403
    for invalid in (start - timedelta(seconds=1), to_utc(clock + timedelta(minutes=6))):
        assert post(client, admin_h, task, "pause", end_at=invalid.isoformat()).status_code == 400
    for supplied in ({}, {"end_at": to_utc(clock + timedelta(minutes=4)).isoformat()}):
        res = post(client, admin_h, task, "pause", **supplied)
        assert res.status_code == 200, res.text
        paused = res.json()
        assert paused["paused"] and paused["status"] == "in_progress"
        assert instant(paused["end_at"]) == to_utc(clock)
    resumed = post(client, admin_h, task, "pause", action="resume").json()
    assert resumed["status"] == "in_progress" and not resumed["paused"] and resumed["end_at"] is None
    assert {"pause", "resume"} <= {h["action"] for h in get(client, admin_h, task, "/history")}


@pytest.mark.parametrize("override", [False, True])
def test_pause_clips_work_periods_and_completion(client, admin_h, teams, clock, override):
    worker = client.post("/api/workers", headers=admin_h, json={"team_id": teams["T1"], "name": "Continue WP"}).json()["id"]
    start = to_utc(clock - timedelta(hours=4))
    end = to_utc(clock - timedelta(hours=1))
    task = make(client, admin_h, teams["T1"], status="in_progress", start_at=start.isoformat(), worker_ids=[worker])
    response = client.put(f"/api/tasks/{task['id']}/segment", headers=admin_h, json={
        "start_at": start.isoformat(), "worker_ids": [worker],
        "periods": {str(worker): [
            {"start_at": (start + timedelta(hours=1)).isoformat(), "end_at": to_utc(clock).isoformat()},
        ]},
    })
    assert response.status_code == 200, response.text
    assert post(client, admin_h, task, "pause", end_at=end.isoformat()).status_code == 200
    paused = get(client, admin_h, task, "/segments")["segments"][0]
    assert paused["paused"] and paused["hours"] == 3 and paused["person_hours"] == 2
    assert paused["workers"][0]["periods"][0]["end_at"] is None
    explicit = {"end_at": to_utc(clock).isoformat()} if override else {}
    res = post(client, admin_h, task, "status", status="done", **explicit)
    assert res.status_code == 200, res.text
    assert instant(res.json()["end_at"]) == (to_utc(clock) if override else end)
    assert not res.json()["paused"]


def test_continue_cross_team_rounds_overdue_and_statistics(client, admin_h, teams, clock):
    leader = login(client, "t1_leader1", "t1_leader1")
    equipment = client.post("/api/equipment", headers=admin_h, json={
        "code": "CONT-WORK", "name": {"en": "Continuation machine"},
    }).json()["id"]
    task = make(client, admin_h, teams["T4"], status="in_progress", kind="maintenance",
                equipment_id=equipment, transferable=False)
    day = (clock - timedelta(days=2)).date()
    with SessionLocal() as db:
        sched = schedule_service.load_schedule(db)
        start, end = map(to_utc, sched.shift_window(day, "night"))
        row = db.get(Task, task["id"])
        row.shift_date, row.shift_kind, row.start_at, row.chain_started_at = day, "night", start, start
        db.commit()
    before = get(client, leader, task)
    assert not before["perms"]["status"] and not before["perms"]["edit"] and before["can_continue"]
    assert instant(before["continue_end_default"]) == end and before["round_no"] is None
    assert post(client, admin_h, task, "continue").status_code == 400
    assert post(client, leader, task, "continue", end_at=(start - timedelta(seconds=1)).isoformat()).status_code == 400

    response = post(client, leader, task, "continue")
    assert response.status_code == 200, response.text
    new = response.json()
    old = get(client, admin_h, task)
    assert (old["status"], old["continued"], old["round_no"]) == ("handed_over", True, 1)
    assert instant(old["end_at"]) == end
    assert (new["status"], new["team_id"], new["round_no"]) == ("not_started", teams["T1"], 2)
    assert new["shift_date"] == str(clock.date()) and new["shift_kind"] == "day"
    assert new["lead"] is None and new["workers"] == [] and new["start_at"] is new["end_at"] is None
    assert new["kind"] == "maintenance" and not new["transferable"]
    assert new["chain_started_at"] == old["chain_started_at"] and new["overdue"]
    assert new["handover_count"] == old["handover_count"] == 0
    assert post(client, leader, new, "continue").status_code == 409
    assert post(client, leader, task, "continue").status_code == 409

    segments = get(client, leader, new, "/segments")["segments"]
    assert [(s["kind"], s["round_no"], s["continued"]) for s in segments] == [
        (None, 1, True), ("continue", 2, False),
    ]
    assert new["id"] in {r["id"] for r in client.get("/api/overdue", headers=admin_h).json()}
    board = client.get("/api/board", headers=leader, params={"team_id": teams["T1"]}).json()
    assert new["id"] in {r["id"] for r in board["todo"]}
    assert new["id"] not in {r["id"] for r in board["received"]}
    stats = client.get("/api/equipment-stats", headers=admin_h, params={"start": str(day), "end": str(clock.date())}).json()
    row = next(r for r in stats["items"] if r["equipment"]["id"] == equipment)
    assert row["handovers"] == 0 and row["total"] == 1
    with SessionLocal() as db:
        edge = db.scalar(select(TaskHandover).where(TaskHandover.to_task_id == new["id"]))
        assert edge.kind == "continue"
        for lang, label in (("zh", "接着干"), ("sr", "Nastavi rad"), ("en", "Continue work")):
            sheet = build_workbook(db, day, clock.date(), None, None, lang).active
            stage = next(r for r in sheet.iter_rows(min_row=2, values_only=True) if r[0] == task["id"])
            assert any(isinstance(value, str) and value.startswith(label + " ") for value in stage)
        logs = db.scalars(select(AuditLog).where(
            AuditLog.entity == "task", AuditLog.entity_id.in_([str(task["id"]), str(new["id"])]),
            AuditLog.action == "continue",
        )).all()
        assert {l.entity_id for l in logs} == {str(task["id"]), str(new["id"])}


def test_continue_paused_and_permission_denied(client, admin_h, teams, clock):
    start = to_utc(clock - timedelta(hours=3))
    end = to_utc(clock - timedelta(hours=2))
    task = make(client, admin_h, teams["T1"], status="in_progress", start_at=start.isoformat())
    off_duty = login(client, "t4_leader1", "t4_leader1")
    assert post(client, off_duty, task, "continue").status_code == 403
    assert post(client, admin_h, task, "pause", end_at=end.isoformat()).status_code == 200
    response = post(client, admin_h, task, "continue", team_id=teams["T1"])
    assert response.status_code == 200, response.text
    assert response.json()["shift_date"] == str(clock.date())
    assert instant(get(client, admin_h, task)["end_at"]) == end


def test_pause_clears_busy_status(client, admin_h, teams, clock):
    worker = client.post("/api/workers", headers=admin_h, json={"team_id": teams["T1"], "name": "Continue Duty"}).json()["id"]
    task = make(client, admin_h, teams["T1"], status="in_progress", worker_ids=[worker])

    def state():
        data = client.get("/api/duty", headers=admin_h).json()
        return next(r["status"] for group in data["teams"] for r in group["workers"] if r["worker"]["id"] == worker)

    assert state() == "busy"
    assert post(client, admin_h, task, "pause").status_code == 200
    assert state() == "idle"
    make(client, admin_h, teams["T1"], worker_ids=[worker])
    assert state() == "assigned"


def test_paused_transferable_sub_is_still_auto_handed_over(client, admin_h, teams, clock):
    """可移交的子项目点了「今天先到这」也照样自动移交（用户 2026-12-15）；那一段按暂停时间结束。"""
    res = client.post("/api/projects", headers=admin_h, json={
        "name": "Continue project", "lang": "en", "team_id": teams["T4"], "transferable": True,
        "subs": [{"content": "Keep working", "team_id": teams["T4"]},
                 {"content": "Only T4", "team_id": teams["T4"]}],
    })
    assert res.status_code == 201, res.text
    task, fixed = res.json()["subs"]
    paused_at = clock.replace(hour=5)
    with SessionLocal() as db:
        for tid in (task["id"], fixed["id"]):
            row = db.get(Task, tid)
            row.shift_date, row.shift_kind = clock.date(), "night"
            row.start_at, row.status = to_utc(clock.replace(hour=4)), "in_progress"
        db.get(Task, fixed["id"]).transferable = False  # 子项目自己设了「不可移交」
        db.commit()
    for t in (task, fixed):
        assert post(client, admin_h, t, "pause", action="pause",
                    end_at=to_utc(paused_at).isoformat()).status_code == 200
        assert get(client, admin_h, t)["paused"]
    with SessionLocal() as db:
        due = {t.id for t in project_service.due_for_auto_handover(db, clock)}
        assert task["id"] in due and fixed["id"] not in due  # 不可移交的照旧留在原班组
        created = project_service.auto_handover(db, clock)
        db.commit()
        new = next(t for t in created if t.source_task_id == task["id"])
        assert new.team_id == teams["T1"] and new.status == "not_started"
    old = get(client, admin_h, task)
    assert old["status"] == "handed_over" and instant(old["end_at"]) == to_utc(paused_at)
    assert get(client, admin_h, fixed)["status"] == "in_progress"


def test_paused_project_sub_can_continue_on_non_transferable_project(client, admin_h, teams, clock):
    res = client.post("/api/projects", headers=admin_h, json={
        "name": "Continue project", "lang": "en", "team_id": teams["T4"], "transferable": True,
        "subs": [{"content": "Keep working", "team_id": teams["T4"]}],
    })
    assert res.status_code == 201, res.text
    task = res.json()["subs"][0]
    with SessionLocal() as db:
        row = db.get(Task, task["id"])
        row.shift_date, row.shift_kind = clock.date(), "night"
        row.start_at, row.status = to_utc(clock.replace(hour=4)), "in_progress"
        db.commit()
    assert post(client, admin_h, task, "pause").status_code == 200
    assert get(client, admin_h, task)["paused"]
    project_id = res.json()["id"]
    assert client.patch(f"/api/projects/{project_id}", headers=admin_h, json={"transferable": False}).status_code == 200
    with SessionLocal() as db:
        assert task["id"] not in {t.id for t in project_service.due_for_auto_handover(db, clock)}
    new = post(client, admin_h, task, "continue", team_id=teams["T1"]).json()
    assert new["project"]["id"] == project_id and not new["transferable"]
    moved = client.patch(f"/api/projects/{project_id}", headers=admin_h, json={
        "start_at": (utcnow() + timedelta(days=30)).isoformat(),
    }).json()["subs"][0]
    assert moved["id"] == new["id"] and moved["visible_from"] is None
    assert moved["chain_started_at"] == new["chain_started_at"]


def test_round_creator_with_status_only_can_assign_people(client, admin_h, teams, clock):
    worker = client.post("/api/workers", headers=admin_h, json={
        "team_id": teams["T1"], "name": "Continue Member",
    }).json()["id"]
    account = client.put(f"/api/workers/{worker}/account", headers=admin_h,
                         json={"password": "1111"}).json()["user_id"]
    token = client.post("/api/auth/pin", json={"user_id": account, "pin": "1111"}).json()["access_token"]
    member = {"Authorization": f"Bearer {token}"}
    assert client.post("/api/auth/change-password", headers=member, json={
        "old_password": "1111", "new_password": "2222",
    }).status_code == 204

    task = make(client, admin_h, teams["T1"], status="in_progress", worker_ids=[worker])
    before = get(client, member, task)
    assert before["perms"]["status"] and not before["perms"]["edit"]
    result = post(client, member, task, "continue")
    assert result.status_code == 200, result.text
    new = result.json()
    assert new["can_assign_round"] and not new["can_edit"]
    url = f"/api/tasks/{new['id']}"
    assert client.patch(url, headers=member, json={"content": "Forbidden"}).status_code == 403
    result = client.patch(url, headers=member, json={"lead_worker_id": worker})
    assert result.status_code == 200, result.text
    assert result.json()["lead"]["id"] == worker
    started = post(client, member, new, "status", status="in_progress").json()
    assert not started["can_assign_round"]
    assert client.patch(url, headers=member, json={"lead_worker_id": None}).status_code == 403

    third = post(client, member, new, "continue").json()
    assert third["round_no"] == 3 and third["handover_count"] == 0
    assert get(client, member, third)["round_no"] == 3


def test_started_chain_handed_over_shows_in_progress_and_receiver_picks_start(client, admin_h, teams, clock):
    """用户 2026-12-15：上一班已经开始干、没做完移交过来的，显示「进行中」；开始时间由接手的人选。"""
    started = make(client, admin_h, teams["T4"], status="in_progress",
                   start_at=to_utc(clock - timedelta(hours=8)).isoformat())
    fresh = make(client, admin_h, teams["T4"])
    got = client.post("/api/handover", headers=admin_h, json={
        "task_ids": [started["id"], fresh["id"]], "to_team_id": teams["T1"],
        "end_at": to_utc(clock - timedelta(hours=5)).isoformat()})
    assert got.status_code == 200, got.text
    new_started, new_fresh = got.json()
    assert new_started["status"] == "not_started" and new_started["taken_over"] is True
    assert new_fresh["taken_over"] is False  # 没开始过的照旧是未开始
    # 再往下移交一次（还没人接手）：链前面开始过，照样算
    again = client.post("/api/handover", headers=admin_h, json={"task_ids": [new_started["id"]], "to_team_id": teams["T2"]})
    assert again.status_code == 200, again.text
    assert again.json()[0]["taken_over"] is True

    with SessionLocal() as db:  # 移交过来的时间 = 这一段的录入时间
        for tid in (again.json()[0]["id"], new_fresh["id"]):
            db.get(Task, tid).created_at = to_utc(clock - timedelta(hours=5))
        db.commit()
    # 接手的人点「接着干」选开始时间：早于移交时间的按移交时间
    chosen = to_utc(clock - timedelta(hours=2))
    r = post(client, admin_h, again.json()[0], "status", status="in_progress", start_at=chosen.isoformat())
    assert r.status_code == 200, r.text
    assert instant(r.json()["start_at"]) == chosen and r.json()["taken_over"] is False
    # 直接完成时也能选开始时间；早于移交时间的拉回到移交时间
    r = post(client, admin_h, new_fresh, "status", status="done",
             start_at=to_utc(clock - timedelta(hours=9)).isoformat(), end_at=to_utc(clock - timedelta(hours=1)).isoformat())
    assert r.status_code == 200, r.text
    assert instant(r.json()["start_at"]) == to_utc(clock - timedelta(hours=5))
    assert instant(r.json()["end_at"]) == to_utc(clock - timedelta(hours=1))
