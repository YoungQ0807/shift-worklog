"""Completion periods and one-off shutdown windows survive real task workflows."""

import sys
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app import project_service
from app.config import get_settings
from app.db import SessionLocal
from app.models import Task, User
from app.schedule_service import load_schedule

BASE = "/api/work-planning"


@pytest.fixture
def clock(client, monkeypatch):
    now = [datetime(2027, 1, 13, 13, tzinfo=timezone.utc)]

    def local_now():
        return now[0].astimezone(get_settings().tz).replace(tzinfo=None)

    # Routers and services import these functions directly. Keep all public
    # endpoints on the same clock, including a newly registered planning router.
    for name, module in list(sys.modules.items()):
        if name.startswith("app."):
            if hasattr(module, "utcnow"):
                monkeypatch.setattr(module, "utcnow", lambda: now[0])
            if hasattr(module, "local_now"):
                monkeypatch.setattr(module, "local_now", local_now)
    return now


@pytest.fixture
def workshop(client, admin_h, clock):
    label = uuid4().hex[:8]
    response = client.post("/api/departments", headers=admin_h, json={
        "name_zh": f"工期测试 {label}", "name_sr": f"Plan {label}", "name_en": f"Plan {label}",
    })
    assert response.status_code == 201, response.text
    department = response.json()["id"]
    headers = {**admin_h, "X-Department": str(department)}
    # Isolate each test's windows and tasks from the suite's session-wide DB.
    teams = []
    for i, start in enumerate(("2026-11-01", "2026-10-30", "2026-10-28", "2026-10-26")):
        response = client.post("/api/teams", headers=headers, json={
            "name_en": f"Plan {label} {i}", "kind": "cycle", "is_main": True,
            "pattern": ["day", "day", "middle", "middle", "night", "night", "off", "off"],
            "cycle_start": start,
        })
        assert response.status_code == 201, response.text
        teams.append(response.json()["id"])
    return {"id": department, "h": headers, "teams": teams}


def current_team(workshop, now):
    with SessionLocal() as db:
        schedule = load_schedule(db)
        local = now.astimezone(get_settings().tz).replace(tzinfo=None)
        day, kind = schedule.shift_at(local)
        return schedule.main_team_on(day, kind, workshop["id"]).id


def make_task(client, workshop, **fields):
    response = client.post("/api/tasks", headers=workshop["h"], json={
        "client_id": str(uuid4()), "content": "Long-running workshop work", "lang": "en",
        "team_id": workshop["teams"][0], **fields,
    })
    assert response.status_code == 201, response.text
    return response.json()


def task(client, workshop, item):
    response = client.get(f"/api/tasks/{item['id']}", headers=workshop["h"])
    assert response.status_code == 200, response.text
    return response.json()


def patch_task(client, workshop, item, **fields):
    response = client.patch(f"/api/tasks/{item['id']}", headers=workshop["h"], json=fields)
    assert response.status_code == 200, response.text
    return response.json()


def make_window(client, workshop, kind, start, end):
    response = client.post(f"{BASE}/windows", headers=workshop["h"], json={
        "kind": kind, "start_date": start, "end_date": end,
    })
    assert response.status_code == 201, response.text
    return response.json()


def reminders(client, workshop):
    response = client.get(f"{BASE}/reminders", headers=workshop["h"])
    assert response.status_code == 200, response.text
    return response.json()


def ids(items):
    return {item["id"] for item in items}


def overdue_ids(client, workshop):
    response = client.get("/api/overdue", headers=workshop["h"])
    assert response.status_code == 200, response.text
    return ids(response.json())


def test_old_work_can_get_a_period_without_changing_ordinary_work(client, workshop, clock):
    old = make_task(client, workshop, recorded_at=(clock[0] - timedelta(days=4)).isoformat())
    assert old["work_plan"] is None and old["overdue"]
    assert old["id"] in overdue_ids(client, workshop)
    # Both old alarm causes are present, as on a repeatedly handed-over job.
    with SessionLocal() as db:
        db.get(Task, old["id"]).handover_count = 8
        db.commit()
    planned = patch_task(client, workshop, old, work_plan={"mode": "duration", "days": 30})
    assert planned["age_hours"] >= 96 and planned["handover_count"] == 8
    assert not planned["overdue"] and not planned["late_start"]
    assert planned["id"] not in overdue_ids(client, workshop)
    filtered = client.get("/api/tasks", headers=workshop["h"], params={"overdue": True}).json()["items"]
    assert planned["id"] not in ids(filtered)
    assert planned["id"] in ids(reminders(client, workshop)["active"])
    deadline = datetime.fromisoformat(planned["work_plan"]["due_at"])
    clock[0] = deadline - timedelta(seconds=1)
    assert not task(client, workshop, planned)["overdue"]
    assert planned["id"] not in overdue_ids(client, workshop)
    clock[0] = deadline
    assert task(client, workshop, planned)["overdue"]
    assert planned["id"] in overdue_ids(client, workshop)
    ordinary = patch_task(client, workshop, planned, work_plan={"mode": "normal"})
    assert ordinary["work_plan"] is None and ordinary["overdue"]


@pytest.mark.parametrize("start,expected_due", [
    ("2027-03-27T11:00:00+00:00", "2027-03-28T22:00:00+00:00"),
    ("2027-10-30T10:00:00+00:00", "2027-10-31T23:00:00+00:00"),
])
def test_days_end_at_local_midnight_across_dst(client, workshop, clock, start, expected_due):
    clock[0] = datetime.fromisoformat(start)
    item = make_task(client, workshop, work_plan={"mode": "duration", "days": 2})
    assert datetime.fromisoformat(item["work_plan"]["due_at"]) == datetime.fromisoformat(expected_due)
    clock[0] = datetime.fromisoformat(expected_due) - timedelta(seconds=1)
    assert not task(client, workshop, item)["overdue"]
    clock[0] += timedelta(seconds=1)
    assert task(client, workshop, item)["overdue"]
    assert item["id"] in overdue_ids(client, workshop)


def test_editing_days_does_not_restart_the_clock(client, workshop, clock):
    item = make_task(client, workshop, work_plan={"mode": "duration", "days": 30})
    first = item["work_plan"]
    clock[0] += timedelta(days=4)
    edited = patch_task(client, workshop, item, work_plan={"mode": "duration", "days": 60})
    assert edited["work_plan"]["starts_at"] == first["starts_at"]
    assert datetime.fromisoformat(edited["work_plan"]["due_at"]) - datetime.fromisoformat(first["due_at"]) == timedelta(days=30)
    again = patch_task(client, workshop, item, content="Description corrected")
    assert again["work_plan"] == edited["work_plan"]


@pytest.mark.parametrize("project", [False, True])
def test_future_work_period_starts_on_planned_start_without_late_start_alarm(client, workshop, clock, project):
    at = clock[0] + timedelta(days=3)
    team = workshop["teams"][0]
    plan = {"mode": "duration", "days": 5}
    if project:
        response = client.post("/api/projects", headers=workshop["h"], json={
            "name": "Future long-running project", "lang": "en", "team_id": team,
            "start_at": at.isoformat(), "work_plan": plan,
            "subs": [{"content": "Prepare after delivery", "team_id": team}],
        })
        assert response.status_code == 201, response.text
        item = response.json()["subs"][0]
    else:
        item = make_task(client, workshop, team_id=team, planned_at=at.isoformat(), work_plan=plan)
    assert datetime.fromisoformat(item["work_plan"]["starts_at"]) == at
    assert not item["overdue"]
    # Rescheduling before work starts moves the whole completion period.
    at += timedelta(days=2)
    if project:
        project_id = item["project"]["id"]
        response = client.patch(f"/api/projects/{project_id}", headers=workshop["h"], json={"start_at": at.isoformat()})
        assert response.status_code == 200, response.text
        item = response.json()["subs"][0]
    else:
        item = patch_task(client, workshop, item, planned_at=at.isoformat())
    assert datetime.fromisoformat(item["work_plan"]["starts_at"]) == at
    clock[0] = at
    started_period = task(client, workshop, item)
    assert not started_period["late_start"] and not started_period["overdue"]
    assert item["id"] not in overdue_ids(client, workshop)
    clock[0] += timedelta(days=2)
    assert not task(client, workshop, item)["overdue"]


def test_handover_and_day_shift_continuation_share_one_period(client, workshop, clock):
    main = current_team(workshop, clock[0])
    other = next(team for team in workshop["teams"] if team != main)
    first = make_task(client, workshop, team_id=main, status="in_progress",
                      start_at=(clock[0] - timedelta(hours=1)).isoformat(),
                      work_plan={"mode": "duration", "days": 30})
    response = client.post("/api/handover", headers=workshop["h"], json={"task_ids": [first["id"]], "to_team_id": other})
    assert response.status_code == 200, response.text
    second = response.json()[0]
    assert second["work_plan"] == first["work_plan"] and second["handover_count"] == 1
    response = client.post(f"/api/tasks/{second['id']}/status", headers=workshop["h"], json={"status": "in_progress"})
    assert response.status_code == 200, response.text
    clock[0] += timedelta(hours=1)
    response = client.post(f"/api/tasks/{second['id']}/continue", headers=workshop["h"], json={"team_id": main})
    assert response.status_code == 200, response.text
    latest = response.json()
    assert latest["work_plan"] == first["work_plan"] and latest["handover_count"] == 1
    assert latest["round_no"] == 2 and not latest["overdue"]
    active = ids(reminders(client, workshop)["active"])
    assert active & {first["id"], second["id"], latest["id"]} == {latest["id"]}
    revised = patch_task(client, workshop, latest, work_plan={"mode": "duration", "days": 45})
    assert task(client, workshop, first)["work_plan"] == revised["work_plan"]
    assert task(client, workshop, second)["work_plan"] == revised["work_plan"]


def test_project_period_covers_current_and_new_children(client, workshop, clock):
    team = workshop["teams"][0]
    response = client.post("/api/projects", headers=workshop["h"], json={
        "name": "Two-month overhaul", "lang": "en", "team_id": team,
        "work_plan": {"mode": "duration", "days": 30},
        "subs": [{"content": "Prepare", "team_id": team}, {"content": "Replace", "team_id": team}],
    })
    assert response.status_code == 201, response.text
    project = response.json()
    assert all(child["work_plan"] == project["work_plan"] for child in project["subs"])
    independent = client.patch(f"/api/tasks/{project['subs'][0]['id']}", headers=workshop["h"], json={
        "work_plan": {"mode": "duration", "days": 5},
    })
    assert independent.status_code in (400, 409), independent.text
    clock[0] += timedelta(days=3)
    response = client.patch(f"/api/projects/{project['id']}", headers=workshop["h"], json={
        "work_plan": {"mode": "duration", "days": 60},
    })
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["work_plan"]["starts_at"] == project["work_plan"]["starts_at"]
    assert all(child["work_plan"] == updated["work_plan"] for child in updated["subs"])
    response = client.post(f"/api/projects/{project['id']}/subs", headers=workshop["h"], json={
        "lang": "en", "subs": [{"content": "Added later", "team_id": team}],
    })
    assert response.status_code == 200, response.text
    assert len(response.json()["subs"]) == 3
    assert all(child["work_plan"] == updated["work_plan"] for child in response.json()["subs"])


@pytest.mark.parametrize("window_first", [False, True])
def test_monthly_waiting_work_appears_for_the_whole_shutdown(client, workshop, clock, window_first):
    main = current_team(workshop, clock[0])
    window = make_window(client, workshop, "monthly", "2027-01-15", "2027-01-17") if window_first else None
    item = make_task(client, workshop, team_id=main, work_plan={"mode": "monthly"})
    if not window_first:
        assert item["work_plan"]["maintenance_window_id"] is None
        window = make_window(client, workshop, "monthly", "2027-01-15", "2027-01-17")
    pending = task(client, workshop, item)
    assert pending["work_plan"]["maintenance_window_id"] == window["id"]
    assert pending["work_plan"]["waiting"] and not pending["overdue"]
    assert item["id"] in ids(reminders(client, workshop)["waiting"])
    board = client.get("/api/board", headers=workshop["h"], params={"team_id": main}).json()
    assert item["id"] not in ids(board["todo"] + board["received"] + board["planned"])
    assert item["id"] not in overdue_ids(client, workshop)
    for state in ("in_progress", "done"):
        response = client.post(f"/api/tasks/{item['id']}/status", headers=workshop["h"], json={"status": state})
        assert response.status_code in (400, 409), response.text
    # The shutdown begins at factory midnight, not at UTC midnight.
    clock[0] = datetime(2027, 1, 14, 23, tzinfo=timezone.utc)
    visible = task(client, workshop, item)
    assert not visible["work_plan"]["waiting"] and not visible["overdue"] and not visible["late_start"]
    assert item["id"] in ids(reminders(client, workshop)["active"])
    board = client.get("/api/board", headers=workshop["h"], params={"team_id": main}).json()
    assert item["id"] in ids(board["todo"] + board["received"])
    clock[0] = datetime(2027, 1, 17, 22, 59, 59, tzinfo=timezone.utc)
    assert not task(client, workshop, item)["overdue"]
    clock[0] += timedelta(seconds=1)
    assert task(client, workshop, item)["overdue"]
    assert item["id"] in overdue_ids(client, workshop)


def test_waiting_project_never_becomes_busy_or_auto_hands_over(client, workshop, clock):
    main = current_team(workshop, clock[0])
    response = client.post("/api/workers", headers=workshop["h"], json={"name": "Shutdown electrician", "team_id": main})
    assert response.status_code == 201, response.text
    worker = response.json()["id"]
    response = client.post("/api/projects", headers=workshop["h"], json={
        "name": "Annual stoppage", "lang": "en", "team_id": main,
        "work_plan": {"mode": "annual"}, "subs": [{"content": "Wait for stoppage", "worker_id": worker}],
    })
    assert response.status_code == 201, response.text
    item = response.json()["subs"][0]
    response = client.get("/api/duty", headers=workshop["h"])
    assert response.status_code == 200, response.text

    def worker_rows(value):
        if isinstance(value, list):
            for child in value:
                yield from worker_rows(child)
        elif isinstance(value, dict):
            if value.get("worker", {}).get("id") == worker:
                yield value
            for child in value.values():
                if isinstance(child, (dict, list)):
                    yield from worker_rows(child)

    visible_workers = list(worker_rows(response.json()))
    assert visible_workers and all(row["status"] == "idle" for row in visible_workers)
    with SessionLocal() as db:
        row = db.get(Task, item["id"])
        row.shift_date = (clock[0] - timedelta(days=3)).date()
        row.shift_kind = "night"
        db.commit()
        # This team is now off duty and its old shift is long over. A normal
        # transferable child would be handed over; waiting work must stay put.
        later = clock[0].astimezone(get_settings().tz).replace(tzinfo=None) + timedelta(days=3)
        schedule = load_schedule(db)
        assert not schedule.is_on(schedule.team(main), *schedule.shift_at(later))
        created = project_service.auto_handover(db, later)
        db.commit()
        assert item["id"] not in {row.source_task_id for row in created}
    assert task(client, workshop, item)["status"] == "not_started"


def test_legacy_annual_normalizes_while_departments_and_retries_stay_separate(client, workshop, clock, admin_h):
    monthly = make_task(client, workshop, work_plan={"mode": "monthly"})
    annual = make_task(client, workshop, work_plan={"mode": "annual"})
    assert annual["work_plan"]["mode"] == "monthly"
    window = make_window(client, workshop, "monthly", "2027-01-14", "2027-01-16")
    assert task(client, workshop, monthly)["work_plan"]["maintenance_window_id"] == window["id"]
    assert task(client, workshop, annual)["work_plan"]["maintenance_window_id"] == window["id"]
    other = client.post("/api/departments", headers=admin_h, json={"name_en": "Other shutdown " + uuid4().hex[:8]}).json()
    other_h = {**admin_h, "X-Department": str(other["id"])}
    response = client.post(f"{BASE}/windows", headers=other_h, json={
        "kind": "annual", "start_date": "2027-01-14", "end_date": "2027-01-16",
    })
    assert response.status_code == 201, response.text
    assert response.json()["kind"] == "monthly"
    assert task(client, workshop, annual)["work_plan"]["maintenance_window_id"] == window["id"]
    assert window["id"] not in ids(client.get(f"{BASE}/windows", headers=other_h).json())
    assert monthly["id"] not in ids(client.get(f"{BASE}/reminders", headers=other_h).json()["waiting"])
    forbidden = client.put(f"{BASE}/windows/{window['id']}", headers=other_h, json={
        "kind": "monthly", "start_date": "2027-01-15", "end_date": "2027-01-17",
    })
    assert forbidden.status_code in (403, 404), forbidden.text
    # Offline retry of a task, even after its maintenance window was attached,
    # returns the same work rather than creating another pending task or plan.
    response = client.post("/api/tasks", headers=workshop["h"], json={
        "client_id": monthly["client_id"], "content": "Long-running workshop work", "lang": "en",
        "team_id": monthly["team_id"], "work_plan": {"mode": "monthly"},
    })
    assert response.status_code in (200, 201), response.text
    assert response.json()["id"] == monthly["id"]
    assert response.json()["work_plan"]["maintenance_window_id"] == window["id"]


def test_window_changes_reschedule_pending_work_but_cannot_hide_started_work(client, workshop, clock):
    item = make_task(client, workshop, work_plan={"mode": "annual"})
    window = make_window(client, workshop, "annual", "2027-01-15", "2027-01-17")
    response = client.put(f"{BASE}/windows/{window['id']}", headers=workshop["h"], json={
        "kind": "annual", "start_date": "2027-01-16", "end_date": "2027-01-18",
    })
    assert response.status_code == 200, response.text
    pending = task(client, workshop, item)["work_plan"]
    assert datetime.fromisoformat(pending["starts_at"]) == datetime(2027, 1, 15, 23, tzinfo=timezone.utc)
    assert datetime.fromisoformat(pending["due_at"]) == datetime(2027, 1, 18, 23, tzinfo=timezone.utc)
    clock[0] = datetime(2027, 1, 16, 12, tzinfo=timezone.utc)
    response = client.post(f"/api/tasks/{item['id']}/status", headers=workshop["h"], json={"status": "in_progress"})
    assert response.status_code == 200, response.text
    assert client.put(f"{BASE}/windows/{window['id']}", headers=workshop["h"], json={
        "kind": "annual", "start_date": "2027-02-01", "end_date": "2027-02-03",
    }).status_code in (400, 409)
    assert client.delete(f"{BASE}/windows/{window['id']}", headers=workshop["h"]).status_code in (400, 409)
    assert item["id"] in ids(reminders(client, workshop)["active"])
    assert not task(client, workshop, item)["work_plan"]["waiting"]


@pytest.mark.parametrize("start,end,first,deadline", [
    ("2027-03-27", "2027-03-28", "2027-03-26T23:00:00+00:00", "2027-03-28T22:00:00+00:00"),
    ("2027-10-30", "2027-10-31", "2027-10-29T22:00:00+00:00", "2027-10-31T23:00:00+00:00"),
])
def test_shutdown_window_uses_local_dates_across_dst(client, workshop, clock, start, end, first, deadline):
    make_window(client, workshop, "annual", start, end)
    item = make_task(client, workshop, work_plan={"mode": "annual"})
    assert datetime.fromisoformat(item["work_plan"]["starts_at"]) == datetime.fromisoformat(first)
    assert datetime.fromisoformat(item["work_plan"]["due_at"]) == datetime.fromisoformat(deadline)
    assert item["work_plan"]["starts_on"] == start
    assert item["work_plan"]["due_on"] == end
    clock[0] = datetime.fromisoformat(first) - timedelta(seconds=1)
    assert task(client, workshop, item)["work_plan"]["waiting"]
    clock[0] += timedelta(seconds=1)
    assert not task(client, workshop, item)["work_plan"]["waiting"]
    clock[0] = datetime.fromisoformat(deadline) - timedelta(seconds=1)
    assert not task(client, workshop, item)["overdue"]
    clock[0] += timedelta(seconds=1)
    assert item["id"] in overdue_ids(client, workshop)


def test_deleting_a_future_window_keeps_work_waiting_for_the_replacement(client, workshop):
    window = make_window(client, workshop, "monthly", "2027-01-15", "2027-01-17")
    item = make_task(client, workshop, work_plan={"mode": "monthly"})
    assert item["work_plan"]["maintenance_window_id"] == window["id"]
    response = client.delete(f"{BASE}/windows/{window['id']}", headers=workshop["h"])
    assert response.status_code == 204, response.text
    waiting = task(client, workshop, item)
    assert waiting["work_plan"]["maintenance_window_id"] is None
    assert waiting["work_plan"]["starts_at"] is None and waiting["work_plan"]["due_at"] is None
    assert waiting["work_plan"]["waiting"] and not waiting["overdue"]
    assert item["id"] in ids(reminders(client, workshop)["waiting"])
    replacement = make_window(client, workshop, "monthly", "2027-02-01", "2027-02-03")
    assert task(client, workshop, item)["work_plan"]["maintenance_window_id"] == replacement["id"]


def test_window_date_validation_does_not_create_unusable_schedules(client, workshop):
    for start, end in (("2027-01-16", "2027-01-15"), ("2026-12-01", "2026-12-31")):
        response = client.post(f"{BASE}/windows", headers=workshop["h"], json={
            "kind": "monthly", "start_date": start, "end_date": end,
        })
        assert response.status_code == 400, response.text
    response = client.get(f"{BASE}/windows", headers=workshop["h"])
    assert response.status_code == 200 and response.json() == []


def test_member_and_team_leader_cannot_manage_department_shutdowns(client, workshop, leader_h, admin_h):
    body = {"kind": "monthly", "start_date": "2027-01-15", "end_date": "2027-01-17"}
    assert client.post(f"{BASE}/windows", headers=leader_h, json=body).status_code == 403
    role = next(role for role in client.get("/api/roles", headers=admin_h).json() if role["code"] == "member")
    response = client.post("/api/workers", headers=workshop["h"], json={
        "name": "Window read-only member", "team_id": workshop["teams"][0],
    })
    worker = response.json()["id"]
    client.patch(f"/api/workers/{worker}", headers=admin_h, json={"role_id": role["id"]})
    response = client.put(f"/api/workers/{worker}/account", headers=admin_h, json={"password": "Plan2027"})
    assert response.status_code == 200, response.text
    user_id = response.json()["user_id"]
    with SessionLocal() as db:
        db.get(User, user_id).must_change_password = False
        db.commit()
    response = client.post("/api/auth/pin", json={"user_id": user_id, "pin": "Plan2027"})
    assert response.status_code == 200, response.text
    member_h = {"Authorization": "Bearer " + response.json()["access_token"]}
    assert client.post(f"{BASE}/windows", headers=member_h, json=body).status_code == 403
    window = make_window(client, workshop, "monthly", "2027-01-15", "2027-01-17")
    assert client.put(f"{BASE}/windows/{window['id']}", headers=member_h, json=body).status_code == 403
    assert client.delete(f"{BASE}/windows/{window['id']}", headers=member_h).status_code == 403
    # A team leader cannot bypass department-level permission with a header.
    spoofed = {**leader_h, "X-Department": str(workshop["id"])}
    assert client.post(f"{BASE}/windows", headers=spoofed, json=body).status_code == 403


@pytest.mark.parametrize("plan", [{"mode": "duration", "days": 0}, {"mode": "duration", "days": 3651}])
def test_invalid_periods_are_rejected(client, workshop, plan):
    response = client.post("/api/tasks", headers=workshop["h"], json={
        "client_id": str(uuid4()), "content": "Invalid work period", "lang": "en",
        "team_id": workshop["teams"][0], "work_plan": plan,
    })
    assert response.status_code == 422, response.text


def test_offline_duration_keeps_saved_day_and_retry_does_not_extend_it(client, workshop, clock):
    saved = clock[0] - timedelta(days=2)
    client_id = str(uuid4())
    item = make_task(client, workshop, client_id=client_id, recorded_at=saved.isoformat(),
                     work_plan={"mode": "duration", "days": 2})
    saved_day = saved.astimezone(get_settings().tz).date()
    assert datetime.fromisoformat(item["work_plan"]["starts_at"]) == saved
    assert item["work_plan"]["starts_on"] == saved_day.isoformat()
    assert item["work_plan"]["due_on"] == (saved_day + timedelta(days=1)).isoformat()
    assert item["overdue"]
    clock[0] += timedelta(hours=2)
    retry = make_task(client, workshop, client_id=client_id, recorded_at=saved.isoformat(),
                      work_plan={"mode": "duration", "days": 60})
    assert retry["id"] == item["id"]
    assert retry["work_plan"] == item["work_plan"]


def test_old_normal_work_first_given_a_duration_starts_counting_today(client, workshop, clock):
    item = make_task(client, workshop, recorded_at=(clock[0] - timedelta(days=2)).isoformat())
    assert item["overdue"]
    planned = patch_task(client, workshop, item, work_plan={"mode": "duration", "days": 2})
    today = clock[0].astimezone(get_settings().tz).date()
    assert datetime.fromisoformat(planned["work_plan"]["starts_at"]) == clock[0]
    assert planned["work_plan"]["starts_on"] == today.isoformat()
    assert planned["work_plan"]["due_on"] == (today + timedelta(days=1)).isoformat()
    assert not planned["overdue"]
