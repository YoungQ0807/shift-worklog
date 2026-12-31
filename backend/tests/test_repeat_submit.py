"""同一请求两个会话同时发，再顺序重发。核对实际写入和留痕。"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.models import AuditLog, TaskHandover
from .test_exam_papers import approved, assignment, publish, room, shop  # noqa: F401
from .test_spare_merge import check, inspect, pairs, quiet_health  # noqa: F401
from .test_spares import BASE, amounts, api_part, api_receive, api_stock, spare_workshop  # noqa: F401
from .test_task_continue import make, teams  # noqa: F401
from .test_topology import _ask, ledger  # noqa: F401


def race(first, second):
    start = Barrier(2)

    def run(call):
        start.wait(timeout=10)
        return call()

    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(run, [first, second]))


def repeat(client, headers, path, body, *, conflict=None):
    def send():
        if body is None:
            return client.delete(path, headers=headers)
        return client.post(path, headers=headers, json=body)

    a, b = race(send, send)
    if not a.is_success:
        a, b = b, a
    assert a.is_success, a.text
    assert b.status_code == (conflict or a.status_code), b.text
    again = send()
    assert again.status_code == (conflict or a.status_code), again.text
    if body is not None and not conflict:
        if path.endswith(("/pause", "/status")):  # 班次和默认接续时间会随时钟变化
            for field in ("status", "end_at", "updated_at"):
                assert a.json()[field] == b.json()[field] == again.json()[field]
        else:
            assert again.json() == a.json()
    return a


def actions(entity, ident, action):
    with SessionLocal() as db:
        return db.scalars(select(AuditLog.field).where(AuditLog.entity == entity,
                          AuditLog.entity_id == str(ident), AuditLog.action == action)).all()


@pytest.mark.parametrize("action", ["status", "pause", "continue", "handover", "discard"])
def test_task(client, admin_h, teams, action):
    task = make(client, admin_h, teams["T1"], status="in_progress")
    tid = task["id"]
    path = f"/api/tasks/{tid}/{action}"
    body = {"status": {"status": "done", "expect": "in_progress"},
            "continue": {"team_id": teams["T1"]}, "discard": {"reason": "重复安排"}}.get(action, {})
    if action == "handover":
        path, body = "/api/handover", {"task_ids": [tid], "to_team_id": teams["T2"]}
    repeat(client, admin_h, path, body, conflict=409 if action in ("continue", "handover", "discard") else None)
    if action in ("continue", "handover"):
        with SessionLocal() as db:
            assert len(db.scalars(select(TaskHandover).where(TaskHandover.from_task_id == tid)).all()) == 1
    else:
        assert actions("task", tid, action).count("end_at" if action == "pause" else "status") == 1


def test_pause_explicit_time_and_resume(client, admin_h, teams):
    task = make(client, admin_h, teams["T1"], status="in_progress")
    path = f"/api/tasks/{task['id']}/pause"
    start = datetime.fromisoformat(task["start_at"])
    # 客户端时钟略快，服务器按现在记。重发仍保留第一次的时间。
    repeat(client, admin_h, path, {"end_at": (start + timedelta(minutes=2)).isoformat()})
    corrected = repeat(client, admin_h, path, {"end_at": task["start_at"]})
    assert datetime.fromisoformat(corrected.json()["end_at"]) == start
    resumed = repeat(client, admin_h, path, {"action": "resume"})
    assert not resumed.json()["paused"]
    assert actions("task", task["id"], "resume") == ["end_at"]


@pytest.mark.parametrize("team", [True, False])
def test_overtime(client, admin_h, teams, team):
    body = dict(day="2033-04-17", shift_kind="day", until="18:00", team_id=teams["T1"])
    if not team:
        worker = client.post("/api/workers", headers=admin_h, json={
            "name": "Repeat " + uuid4().hex[:8], "team_id": body.pop("team_id")}).json()
        body["worker_ids"] = [worker["id"]]
    response = repeat(client, admin_h, "/api/overtime", body)
    oid = response.json()[0]["id"]
    rows = client.get("/api/overtime", headers=admin_h, params={"start": body["day"], "end": body["day"]})
    assert [r["id"] for r in rows.json() if r["team_id"] == body.get("team_id")
            and r["worker_id"] == body.get("worker_ids", [None])[0]] == [oid]
    before = len(actions("overtime", oid, "delete"))  # SQLite 删除后可能复用主键
    repeat(client, admin_h, f"/api/overtime/{oid}", None, conflict=404)
    assert len(actions("overtime", oid, "delete")) == before + 1


def test_log(client, admin_h, teams):
    tid = make(client, admin_h, teams["T1"])["id"]
    repeat(client, admin_h, f"/api/tasks/{tid}/logs",
           dict(client_id=str(uuid4()), lang="zh", content="记录温度"))
    assert actions("task", tid, "log") == ["log"]


def test_delete_log(client, admin_h, teams):
    tid = make(client, admin_h, teams["T1"])["id"]
    log = client.post(f"/api/tasks/{tid}/logs", headers=admin_h,
                      json=dict(lang="zh", content="临时记录")).json()
    repeat(client, admin_h, f"/api/task-logs/{log['id']}", None, conflict=404)
    assert actions("task", tid, "log_delete") == ["log"]


def test_inventory(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w)
    path = f"{BASE}/{part['id']}"

    def post(url, **body):
        def send():
            return client.post(url, headers=w["h"], json=body)

        a, b = race(send, send)
        assert any(r.is_success for r in (a, b))
        assert all(r.is_success or r.status_code == 409 for r in (a, b))
        replay = send()
        assert replay.is_success, replay.text
        return replay.json()

    post(path + "/receive", client_id=str(uuid4()), location="A", quantity=5)
    balance, = api_stock(client, w, part)["balances"]
    post(path + "/count", client_id=str(uuid4()), quantity=6, balance_id=balance["id"],
         expected_version=balance["version"], note="实盘")
    for action in ("cancel", "confirm"):
        usage = post(BASE + "/usages", client_id=str(uuid4()), spare_id=part["id"], quantity=2)
        assert amounts(api_stock(client, w, part)) == (6, 2, 4)
        url = f"{BASE}/usages/{usage['id']}"
        post(url + "/" + action)
        assert amounts(api_stock(client, w, part)) == ((6, 0, 6) if action == "cancel" else (4, 0, 4))
    post(url + "/return", client_id=str(uuid4()), quantity=1, note="退回")
    assert amounts(api_stock(client, w, part)) == (5, 0, 5)
    rows = client.get(BASE + "/movements", headers=w["h"], params={"spare_id": part["id"]}).json()["items"]
    assert sorted(r["kind"] for r in rows) == ["count", "in", "issue", "return"]


def test_merge(client, spare_workshop):
    w = spare_workshop
    keep, other = api_part(client, w), api_part(client, w)
    api_receive(client, w, keep, 2)
    api_receive(client, w, other, 3)
    check(client, w)
    issue, = pairs(client, w)
    plan = inspect(client, w, issue, keep)
    repeat(client, w["h"], BASE + "/merge/confirm", dict(issue_id=issue["id"], keep_id=keep["id"],
           token=plan["token"], confirm=True), conflict=409)
    assert amounts(api_stock(client, w, keep)) == (5, 0, 5)
    assert len(actions("spare_part", keep["id"], "merge")) == 1


def test_exam(client, room, shop):
    _, exam = publish(client, room, approved(client, shop)["id"])
    mine = assignment(client, room.one)
    session = client.post(mine + "/start", headers=room.one).json()["session"]
    repeat(client, room.one, mine + "/submit", {"session": session})
    assert len(actions("exam_paper", exam["id"], "submit")) == 1


@pytest.mark.parametrize("cancel", [False, True])
def test_proposal(client, admin_h, ledger, monkeypatch, cancel):
    monkeypatch.setattr("app.outbound.external_qa_allowed", lambda db: True)
    q, _ = _ask(client, admin_h, monkeypatch, [
        {"action": "update", "item": "link", "target": "T-001", "values": {"a_port": "6"}}])
    path = f"/api/assistant/{q['id']}/proposal"

    def decide(accept=True):
        return client.post(path, headers=admin_h, json={"accept": accept})

    results = race(decide, lambda: decide(not cancel))
    assert sorted(r.status_code for r in results) == [200, 409]
    assert decide().status_code == 409
    winner = next(r.json() for r in results if r.is_success)
    applied = winner["status"] == "applied"
    assert cancel or applied
    assert client.get("/api/topology", headers=admin_h).json()["version"] == 1 + applied
