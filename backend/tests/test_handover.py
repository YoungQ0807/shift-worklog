import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.db import SessionLocal
from app.models import Task
from app.routers import handover as handover_router
from app.schedule_service import load_schedule
from app.task_service import to_utc

from .conftest import login


@pytest.fixture(scope="module")
def teams(client, admin_h):
    return {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}


@pytest.fixture(scope="module")
def t2_h(client):
    return login(client, "t2_leader1", "t2_leader1")


def new_task(client, h, **kw):
    body = {"client_id": str(uuid.uuid4()), "content": "Pregled pumpe 4", "lang": "sr"} | kw
    r = client.post("/api/tasks", headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_default_target(client, leader_h, teams):
    r = client.get("/api/handover/default", headers=leader_h, params={"team_id": teams["T1"]}).json()
    assert r["to_team_id"] in teams.values() and r["to_team_id"] != teams["T1"]


@pytest.fixture
def segment_clock(monkeypatch):
    local = datetime(2026, 11, 21, 12)
    monkeypatch.setattr(handover_router, "local_now", lambda: local)
    monkeypatch.setattr(handover_router, "utcnow", lambda: to_utc(local))
    return local


def set_segment(db, task_id, local_start):
    task = db.get(Task, task_id)
    task.shift_date, task.shift_kind = local_start.date(), "day"
    task.start_at = to_utc(local_start)
    db.commit()


def test_handover_flow(client, leader_h, t2_h, teams, segment_clock):
    t = new_task(client, leader_h, leftover="Nedostaje zaptivka", status="in_progress")
    with SessionLocal() as db:
        set_segment(db, t["id"], segment_clock - timedelta(hours=2))
        sched = load_schedule(db)
        expected = sched.receiving_slot(sched.team(teams["T2"]), segment_clock)
    # 加一张图
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (50, 50)).save(buf, "JPEG")
    client.post(f"/api/tasks/{t['id']}/attachments", headers=leader_h,
                files={"file": ("a.jpg", buf.getvalue(), "image/jpeg")}, data={"client_id": str(uuid.uuid4())})

    # 2 班不能移交 1 班的任务
    r = client.post("/api/handover", headers=t2_h, json={"task_ids": [t["id"]], "to_team_id": teams["T3"]})
    assert r.status_code == 403
    r = client.post("/api/handover", headers=leader_h,
                    json={"task_ids": [t["id"]], "to_team_id": teams["T2"], "note": "等备件到货再装", "lang": "zh"})
    assert r.status_code == 200, r.text
    new = r.json()[0]
    assert new["team_id"] == teams["T2"] and new["source_task_id"] == t["id"]
    assert new["status"] == "not_started" and new["handover_count"] == 1
    assert new["start_at"] is None and new["end_at"] is None
    assert (new["shift_date"], new["shift_kind"]) == (expected[0].isoformat(), expected[1])
    assert new["content"]["sr"] == "Pregled pumpe 4" and new["source_lang"] == "sr"
    assert new["leftover"]["zh"] == "等备件到货再装" and new["leftover"]["sr"] is None
    assert new["workers"] == [] and len(new["attachments"]) == 1
    assert new["handover_in"]["team_id"] == teams["T1"] and new["handover_in"]["note"] == "等备件到货再装"
    assert new["chain_started_at"] == t["chain_started_at"]
    assert new["can_edit"] is False  # 1 班长看 2 班的任务

    old = client.get(f"/api/tasks/{t['id']}", headers=leader_h).json()
    assert old["status"] == "handed_over" and old["can_edit"] is False
    assert datetime.fromisoformat(old["end_at"]) == to_utc(segment_clock)
    assert old["handover_out"]["team_id"] == teams["T2"] and old["handover_out"]["task_id"] == new["id"]
    # 已移交的不能再改、再移交
    assert client.patch(f"/api/tasks/{t['id']}", headers=leader_h, json={"content": "x"}).status_code == 409
    assert client.post("/api/handover", headers=leader_h, json={"task_ids": [t["id"]]}).status_code == 409

    # 2 班能处理收到的任务，图片能看
    assert client.post(f"/api/tasks/{new['id']}/status", headers=t2_h, json={"status": "done"}).status_code == 200
    assert client.get(new["attachments"][0]["url_thumb"]).status_code == 200

    hist = client.get(f"/api/tasks/{t['id']}/history", headers=leader_h).json()
    assert {"status", "to_team", "end_at"} <= {h["field"] for h in hist if h["action"] == "handover"}
    hist2 = client.get(f"/api/tasks/{new['id']}/history", headers=t2_h).json()
    assert hist2[0]["action"] == "receive"


def test_handover_default_and_keep_leftover(client, leader_h, teams):
    t = new_task(client, leader_h, leftover="Proveriti sutra")
    default = client.get("/api/handover/default", headers=leader_h, params={"team_id": teams["T1"]}).json()["to_team_id"]
    new = client.post("/api/handover", headers=leader_h, json={"task_ids": [t["id"]]}).json()[0]
    assert new["team_id"] == default
    assert new["leftover"]["sr"] == "Proveriti sutra"  # 没填说明时沿用原遗留问题
    assert new["handover_in"]["default_team_id"] == default


def test_batch_handover(client, leader_h, teams):
    a, b = new_task(client, leader_h), new_task(client, leader_h)
    r = client.post("/api/handover", headers=leader_h, json={"task_ids": [a["id"], b["id"]], "to_team_id": teams["T4"]})
    assert [t["source_task_id"] for t in r.json()] == [a["id"], b["id"]]
    # 其中一条不能移交 → 整批都不移交
    c, d = new_task(client, leader_h), new_task(client, leader_h, status="done")
    r = client.post("/api/handover", headers=leader_h, json={"task_ids": [c["id"], d["id"]], "to_team_id": teams["T4"]})
    assert r.status_code == 409  # 已完成的任务不能移交
    assert client.get(f"/api/tasks/{c['id']}", headers=leader_h).json()["status"] == "not_started"


def test_discard(client, leader_h, t2_h):
    t = new_task(client, leader_h)
    assert client.post(f"/api/tasks/{t['id']}/discard", headers=leader_h, json={"reason": " "}).status_code == 400
    assert client.post(f"/api/tasks/{t['id']}/discard", headers=t2_h, json={"reason": "x"}).status_code == 403
    r = client.post(f"/api/tasks/{t['id']}/discard", headers=leader_h, json={"reason": "设备已报废", "lang": "zh"})
    body = r.json()
    assert body["status"] == "discarded" and body["discard_reason"]["zh"] == "设备已报废"
    assert body["discarded_by_name"] == "t1_leader1" and body["discarded_at"]
    assert client.post(f"/api/tasks/{t['id']}/discard", headers=leader_h, json={"reason": "again"}).status_code == 409
    hist = client.get(f"/api/tasks/{t['id']}/history", headers=leader_h).json()
    assert any(h["action"] == "discard" and h["field"] == "status" for h in hist)


def test_overdue_and_settings(client, admin_h, leader_h, teams):
    t = new_task(client, leader_h)
    assert t["overdue"] is False
    # 把第一次录入时间改到 30 小时前
    with SessionLocal() as db:
        db.get(Task, t["id"]).chain_started_at = datetime.now(timezone.utc) - timedelta(hours=30)
        db.commit()
    got = client.get(f"/api/tasks/{t['id']}", headers=leader_h).json()
    assert got["overdue"] is True and got["age_hours"] >= 30
    ids = [x["id"] for x in client.get("/api/overdue", headers=leader_h).json()]
    assert t["id"] in ids
    assert t["id"] in [x["id"] for x in client.get("/api/tasks", headers=leader_h, params={"overdue": True}).json()["items"]]

    assert client.put("/api/settings", headers=leader_h, json={"overdue_hours": 48, "overdue_handovers": 3}).status_code == 403
    assert client.put("/api/settings", headers=admin_h, json={"overdue_hours": 48, "overdue_handovers": 3}).json()["overdue_hours"] == 48
    assert client.get(f"/api/tasks/{t['id']}", headers=leader_h).json()["overdue"] is False
    # 移交次数达到阈值
    client.put("/api/settings", headers=admin_h, json={"overdue_hours": 48, "overdue_handovers": 1})
    moved = client.post("/api/handover", headers=leader_h, json={"task_ids": [t["id"]], "to_team_id": teams["T2"]}).json()[0]
    assert moved["overdue"] is True
    client.put("/api/settings", headers=admin_h, json={"overdue_hours": 24, "overdue_handovers": 3})
    logs = client.get("/api/audit", headers=admin_h, params={"entity": "setting"}).json()["items"]
    assert {l["field"] for l in logs} == {"overdue_hours", "overdue_handovers"}


def test_board(client, leader_h, t2_h, teams):
    mine = new_task(client, leader_h, content="Board todo")
    passed = new_task(client, leader_h, content="Board pass")
    got = client.post("/api/handover", headers=leader_h, json={"task_ids": [passed["id"]], "to_team_id": teams["T2"]}).json()[0]
    b1 = client.get("/api/board", headers=leader_h, params={"team_id": teams["T1"]}).json()
    assert mine["id"] in [t["id"] for t in b1["todo"]]
    assert "handed_out_recent" not in b1  # 已去掉「最近 12 小时移交出去」
    assert b1["next_team_id"] and b1["shift_kind"] in ("day", "middle", "night")
    b2 = client.get("/api/board", headers=t2_h, params={"team_id": teams["T2"]}).json()
    assert got["id"] in [t["id"] for t in b2["received"]]
    assert got["id"] not in [t["id"] for t in b2["todo"]]
    # 超时的排在最前
    assert [t["overdue"] for t in b2["received"]] == sorted([t["overdue"] for t in b2["received"]], reverse=True)


@pytest.mark.parametrize(("time_override", "expected_hour"), [(None, 15), (13, 13), (16, 16), (9, None), (17, None)])
def test_late_handover_end(client, admin_h, teams, monkeypatch, time_override, expected_hour):
    """默认按下班时间（15:00）截止；手动填的可以晚于下班（留下来加班干的那段，16:00），但不能晚于现在、不能早于开始。"""
    now = datetime(2026, 11, 21, 16)
    monkeypatch.setattr(handover_router, "local_now", lambda: now)
    monkeypatch.setattr(handover_router, "utcnow", lambda: to_utc(now))
    task = new_task(client, admin_h, team_id=teams["T1"], status="in_progress")
    with SessionLocal() as db:
        set_segment(db, task["id"], now.replace(hour=10))
    preview = client.get("/api/handover/default", headers=admin_h,
                         params={"team_id": teams["T1"], "task_ids": task["id"]}).json()
    assert datetime.fromisoformat(preview["segment_end_default"]) == to_utc(now.replace(hour=15))
    body = {"task_ids": [task["id"]], "to_team_id": teams["T2"]}
    if time_override is not None:
        body["end_at"] = now.replace(hour=time_override).isoformat()
    r = client.post("/api/handover", headers=admin_h, json=body)
    old = client.get(f"/api/tasks/{task['id']}", headers=admin_h).json()
    if expected_hour is None:
        assert r.status_code == 400 and r.json()["detail"] == "invalid handover end time"
        assert old["status"] == "in_progress" and old["end_at"] is None
    else:
        assert r.status_code == 200, r.text
        assert datetime.fromisoformat(old["end_at"]) == to_utc(now.replace(hour=expected_hour))


def test_started_after_shift_end_never_negative(client, admin_h, teams, monkeypatch):
    """下班以后才点的开始（例如没移交、第二天接着干）：默认结束 = 现在，不会比开始还早。"""
    now = datetime(2026, 11, 21, 16)
    monkeypatch.setattr(handover_router, "local_now", lambda: now)
    monkeypatch.setattr(handover_router, "utcnow", lambda: to_utc(now))
    task = new_task(client, admin_h, team_id=teams["T1"], status="in_progress")
    with SessionLocal() as db:
        set_segment(db, task["id"], now.replace(hour=15, minute=30))
    r = client.post("/api/handover", headers=admin_h, json={"task_ids": [task["id"]], "to_team_id": teams["T2"]})
    assert r.status_code == 200, r.text
    old = client.get(f"/api/tasks/{task['id']}", headers=admin_h).json()
    assert datetime.fromisoformat(old["end_at"]) == to_utc(now)


def test_same_team_and_ordered_segments(client, admin_h, teams, segment_clock):
    source = new_task(client, admin_h, team_id=teams["T1"])
    with SessionLocal() as db:
        sched = load_schedule(db)
        team = sched.team(teams["T1"])
        received = sched.receiving_slot(team, segment_clock)
        expected = sched.next_shift_of_team(team, *received)
    preview = client.get("/api/handover/default", headers=admin_h,
                         params={"team_id": teams["T1"], "task_ids": source["id"]}).json()
    assert preview["segment_end_default"] is None
    current = source
    for team_id in (teams["T1"], teams["T2"]):
        r = client.post("/api/handover", headers=admin_h, json={"task_ids": [current["id"]], "to_team_id": team_id})
        assert r.status_code == 200, r.text
        current = r.json()[0]
        if team_id == teams["T1"]:
            middle = current
            assert (middle["shift_date"], middle["shift_kind"]) == (expected[0].isoformat(), expected[1])
    for task in (source, middle, current):
        chain = client.get(f"/api/tasks/{task['id']}/segments", headers=admin_h).json()
        assert [p["id"] for p in chain["segments"]] == [source["id"], middle["id"], current["id"]]
        assert [p["status"] for p in chain["segments"]] == ["handed_over", "handed_over", "not_started"]
        assert all(p["end_at"] is None and p["hours"] is None for p in chain["segments"])
        assert chain["total_hours"] == 0


def test_batch_end_validation_rolls_back_all_segments(client, admin_h, teams, segment_clock):
    tasks = [new_task(client, admin_h, team_id=teams["T1"], status="in_progress") for _ in range(2)]
    with SessionLocal() as db:
        for task, hour in zip(tasks, (9, 11)):
            set_segment(db, task["id"], segment_clock.replace(hour=hour))
    r = client.post("/api/handover", headers=admin_h, json={
        "task_ids": [task["id"] for task in tasks], "to_team_id": teams["T2"],
        "end_at": segment_clock.replace(hour=10).isoformat(),
    })
    assert r.status_code == 400 and r.json()["detail"] == "invalid handover end time"
    for task in tasks:
        old = client.get(f"/api/tasks/{task['id']}", headers=admin_h).json()
        assert old["status"] == "in_progress" and old["end_at"] is None and old["handover_out"] is None


def test_own_team_next_shift_not_on_todays_board(client, admin_h, teams, segment_clock):
    """移交给本班组的下一个班（今天干一点、明天接着干）：新的一段今天不出现在本班组的交接班里，到那个班才出现。"""
    with SessionLocal() as db:
        sched = load_schedule(db)
        team = sched.team(teams["T1"])
        d, k = sched.shift_at(segment_clock)
        on = sched.is_on(team, d, k)
    src = new_task(client, admin_h, team_id=teams["T1"], status="in_progress")
    r = client.post("/api/handover", headers=admin_h, json={"task_ids": [src["id"]], "to_team_id": teams["T1"]})
    assert r.status_code == 200, r.text
    nxt = r.json()[0]
    board = client.get("/api/board", headers=admin_h, params={"team_id": teams["T1"]}).json()
    listed = {t["id"] for t in board["received"] + board["todo"]}
    if on:  # 1 班正在上班：今天的交接班里不列新的一段
        assert nxt["id"] not in listed and src["id"] not in listed
    else:  # 不在班时交接班显示它的下一个班，就是新的一段归属的班
        assert nxt["id"] in listed
