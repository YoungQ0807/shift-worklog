"""按人记工时（用户 2026-12-01）：修改已移交的一段（权限同修改已完成任务）、每个人单独设上班时间。"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app import work_periods
from app.db import SessionLocal
from app.models import Task

H = timedelta(hours=1)


def iso(d):
    return d.isoformat()


@pytest.fixture(scope="module")
def teams(client, admin_h):
    return {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}


@pytest.fixture(scope="module")
def ws(client, admin_h, teams):
    r = client.post("/api/workers/bulk", headers=admin_h, json={"names": ["WP A", "WP B", "WP C"], "team_id": teams["T1"]})
    assert r.status_code == 201
    return [w["id"] for w in r.json()]


def make(client, admin_h, teams, ws, **kw):
    """管理员建一条 1 班的任务（管理员选人不受在岗限制）。"""
    body = {"client_id": str(uuid.uuid4()), "content": "按人记工时", "lang": "zh", "team_id": teams["T1"],
            "lead_worker_id": ws[0], "worker_ids": [ws[1], ws[2]]} | kw
    r = client.post("/api/tasks", headers=admin_h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def segs(client, h, tid):
    r = client.get(f"/api/tasks/{tid}/segments", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_person_hours_unit():
    t = Task(start_at=datetime(2026, 12, 1, 8, tzinfo=timezone.utc), end_at=datetime(2026, 12, 1, 17, tzinfo=timezone.utc))
    P = work_periods.Period
    assert work_periods.person_hours(t, None) == 9
    lunch = [P(datetime(2026, 12, 1, 8, tzinfo=timezone.utc), datetime(2026, 12, 1, 12, tzinfo=timezone.utc)),
             P(datetime(2026, 12, 1, 13, tzinfo=timezone.utc), None)]  # 13:00 到这一段结束
    assert work_periods.person_hours(t, lunch) == 8
    t.end_at = None
    assert work_periods.person_hours(t, lunch) is None  # 还没结束，算不出来


def test_handed_over_segment_edit(client, admin_h, leader_h, teams, ws):
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start, end = now - 10 * H, now - H
    t = make(client, admin_h, teams, ws, status="in_progress", start_at=iso(start))
    r = client.post("/api/handover", headers=admin_h, json={"task_ids": [t["id"]], "to_team_id": teams["T2"], "end_at": iso(end)})
    assert r.status_code == 200, r.text
    s = segs(client, leader_h, t["id"])
    first = s["segments"][0]
    assert first["status"] == "handed_over" and first["hours"] == 9
    assert first["person_hours"] == 27 and [w["hours"] for w in first["workers"]] == [9, 9, 9]
    assert first["workers"][0]["lead"] is True and all(w["periods"] is None for w in first["workers"])
    assert first["can_edit"] is False  # 班长没有「修改已完成任务」权限
    assert segs(client, admin_h, t["id"])["segments"][0]["can_edit"] is True

    body = {"start_at": iso(start), "end_at": iso(end), "lead_worker_id": ws[0], "worker_ids": [ws[1], ws[2]],
            "periods": {str(ws[1]): [{"start_at": iso(start), "end_at": iso(start + 4 * H)},
                                     {"start_at": iso(start + 5 * H), "end_at": None}]}}
    put = lambda h, b: client.put(f"/api/tasks/{t['id']}/segment", headers=h, json=b)
    assert put(leader_h, body).status_code == 403
    r = put(admin_h, body)
    assert r.status_code == 200, r.text
    first = r.json()["segments"][0]
    by = {w["id"]: w for w in first["workers"]}
    assert by[ws[1]]["hours"] == 8 and by[ws[0]]["hours"] == 9 and first["person_hours"] == 26
    assert len(by[ws[1]]["periods"]) == 2 and by[ws[1]]["periods"][1]["end_at"] is None
    assert r.json()["total_person_hours"] == 26

    # 修改记录里有
    hist = client.get(f"/api/tasks/{t['id']}/history", headers=admin_h).json()
    assert any(h["field"] == "work_periods" for h in hist)

    # 整段改短：单独设的时间跟着剪（13:00 之后那段「到结束」跟着新的结束时间）
    r = put(admin_h, body | {"end_at": iso(end - 2 * H)})
    by = {w["id"]: w for w in r.json()["segments"][0]["workers"]}
    assert by[ws[0]]["hours"] == 7 and by[ws[1]]["hours"] == 6

    # 设成和整段一样 = 恢复默认，不存
    full = {str(ws[1]): [{"start_at": iso(start), "end_at": iso(end)}]}
    r = put(admin_h, body | {"periods": full})
    assert all(w["periods"] is None for w in r.json()["segments"][0]["workers"])

    # 去掉一个人，他的单独时间也删掉；工时只算剩下的人
    put(admin_h, body)
    r = put(admin_h, body | {"worker_ids": [ws[2]], "periods": {}})
    first = r.json()["segments"][0]
    assert [w["id"] for w in first["workers"]] == [ws[0], ws[2]] and first["person_hours"] == 18


@pytest.mark.parametrize("periods,detail", [
    (lambda s, e: [{"start_at": iso(s), "end_at": iso(s + 4 * H)}, {"start_at": iso(s + 3 * H), "end_at": iso(e)}], "overlap"),
    (lambda s, e: [{"start_at": iso(s - H), "end_at": iso(s + H)}], "outside the segment"),
    (lambda s, e: [{"start_at": iso(s), "end_at": None}, {"start_at": iso(s + 5 * H), "end_at": iso(e)}], "only the last"),
    (lambda s, e: [{"start_at": iso(s + i * H), "end_at": iso(s + i * H + H / 2)} for i in range(5)], "1..4"),
    (lambda s, e: [{"start_at": iso(s + 2 * H), "end_at": iso(s + H)}], "end before start"),
])
def test_bad_periods(client, admin_h, teams, ws, periods, detail):
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start, end = now - 10 * H, now - H
    t = make(client, admin_h, teams, ws, status="done", start_at=iso(start), end_at=iso(end))
    r = client.put(f"/api/tasks/{t['id']}/segment", headers=admin_h, json={
        "start_at": iso(start), "end_at": iso(end), "lead_worker_id": ws[0], "worker_ids": [ws[1], ws[2]],
        "periods": {str(ws[1]): periods(start, end)}})
    assert r.status_code == 400 and detail in r.json()["detail"], r.text


def test_segment_edit_checks(client, admin_h, teams, ws):
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start, end = now - 5 * H, now - H
    t = make(client, admin_h, teams, ws, status="done", start_at=iso(start), end_at=iso(end))
    put = lambda b: client.put(f"/api/tasks/{t['id']}/segment", headers=admin_h, json={
        "start_at": iso(start), "end_at": iso(end), "lead_worker_id": ws[0], "worker_ids": [ws[1], ws[2]]} | b)
    assert put({"end_at": iso(now + 2 * H)}).json()["detail"] == "end_at in the future"
    assert put({"end_at": None}).json()["detail"] == "end time required"
    assert put({"start_at": iso(end + H / 2), "end_at": iso(end)}).status_code == 400  # 结束早于开始
    r = put({"periods": {"999999": [{"start_at": iso(start), "end_at": iso(end)}]}})
    assert r.status_code == 400 and "not in this segment" in r.json()["detail"]
    # 未开始的段不能用
    t2 = make(client, admin_h, teams, ws)
    r = client.put(f"/api/tasks/{t2['id']}/segment", headers=admin_h, json={"start_at": iso(start)})
    assert r.status_code == 409


def test_in_progress_open_period_then_done(client, admin_h, leader_h, teams, ws):
    """进行中的段：班长平时能改就能用；单独设的最后一段可以「到结束」，点完成后按完成时间算。"""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start = now - 6 * H
    t = make(client, admin_h, teams, ws, status="in_progress", start_at=iso(start))
    body = {"start_at": iso(start), "lead_worker_id": ws[0], "worker_ids": [ws[1], ws[2]],
            "periods": {str(ws[2]): [{"start_at": iso(start), "end_at": iso(start + 2 * H)},
                                     {"start_at": iso(start + 3 * H), "end_at": None}]}}
    seg = segs(client, leader_h, t["id"])["segments"][0]
    assert seg["can_edit"]
    assert client.put(f"/api/tasks/{t['id']}/segment", headers=leader_h, json=body | {"end_at": iso(now)}).status_code == 400
    r = client.put(f"/api/tasks/{t['id']}/segment", headers=leader_h, json=body)
    assert r.status_code == 200, r.text
    by = {w["id"]: w for w in r.json()["segments"][0]["workers"]}
    assert by[ws[2]]["hours"] is None and by[ws[2]]["periods"][1]["end_at"] is None  # 还没结束
    assert client.post(f"/api/tasks/{t['id']}/status", headers=leader_h, json={"status": "done"}).status_code == 200
    by = {w["id"]: w for w in segs(client, admin_h, t["id"])["segments"][0]["workers"]}
    assert by[ws[0]]["hours"] == pytest.approx(6, abs=0.05)
    assert by[ws[2]]["hours"] == pytest.approx(5, abs=0.05)  # 6 小时减去中间 1 小时


def test_export_uses_person_hours(client, admin_h, teams, ws):
    import io

    from openpyxl import load_workbook

    # 新的一个人，只参与这一条（前面的测试里 WP A / B / C 已经有别的工时）
    x = client.post("/api/workers", headers=admin_h, json={"name": "WP Export", "team_id": teams["T1"]}).json()["id"]
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start, end = now - 9 * H, now - H
    t = make(client, admin_h, teams, ws, status="done", start_at=iso(start), end_at=iso(end),
             lead_worker_id=None, worker_ids=[x])
    r = client.put(f"/api/tasks/{t['id']}/segment", headers=admin_h, json={
        "start_at": iso(start), "end_at": iso(end), "worker_ids": [x],
        "periods": {str(x): [{"start_at": iso(start), "end_at": iso(start + 3 * H)}]}})
    assert r.status_code == 200, r.text
    d = (now - 9 * H).date()
    r = client.get("/api/export/tasks", headers=admin_h, params={
        # T1 那天休息时，管理员补录的任务归它的下一个班（可能是两三天后），范围放宽，测试不随日期挂
        "start": str(d - timedelta(days=1)), "end": str(d + timedelta(days=5)), "team_id": teams["T1"], "lang": "en"})
    assert r.status_code == 200
    wb = load_workbook(io.BytesIO(r.content))
    load = next(ws_ for ws_ in wb.worksheets if any(c.value == "WP Export" for c in ws_["A"]))
    row = next(r_ for r_ in load.iter_rows(values_only=True) if r_[0] == "WP Export")
    header = next(load.iter_rows(values_only=True))
    assert row[header.index("Task hours")] == 3  # 这一段 8 小时，他只干了 3 小时


def test_fit_on_handover_and_normal_edit(client, admin_h, teams, ws):
    """单独设的时间跟着这一段走：移交时结束时间改早了 → 超出的剪掉；平时「修改」里去掉的人 → 他的时间删掉。"""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start = now - 8 * H
    t = make(client, admin_h, teams, ws, status="in_progress", start_at=iso(start))
    custom = {str(ws[1]): [{"start_at": iso(start), "end_at": iso(start + 2 * H)},
                           {"start_at": iso(start + 3 * H), "end_at": None}],
              str(ws[2]): [{"start_at": iso(start + H), "end_at": None}]}
    r = client.put(f"/api/tasks/{t['id']}/segment", headers=admin_h, json={
        "start_at": iso(start), "lead_worker_id": ws[0], "worker_ids": [ws[1], ws[2]], "periods": custom})
    assert r.status_code == 200, r.text
    # 平时的「修改」把 C 去掉：他的单独时间一起删
    assert client.patch(f"/api/tasks/{t['id']}", headers=admin_h, json={"worker_ids": [ws[1]]}).status_code == 200
    by = {w["id"]: w for w in segs(client, admin_h, t["id"])["segments"][0]["workers"]}
    assert ws[2] not in by and by[ws[1]]["periods"] is not None
    with SessionLocal() as db:
        assert work_periods.load(db, [t["id"]])[t["id"]].keys() == {ws[1]}
    # 移交时把结束改成开始后 2.5 小时：B 的第二段（3 小时以后）整段剪掉，第一段在里面 → 只剩 08-10，2 小时
    r = client.post("/api/handover", headers=admin_h, json={"task_ids": [t["id"]], "to_team_id": teams["T2"],
                                                              "end_at": iso(start + 2.5 * H)})
    assert r.status_code == 200, r.text
    by = {w["id"]: w for w in segs(client, admin_h, t["id"])["segments"][0]["workers"]}
    assert by[ws[1]]["hours"] == 2 and len(by[ws[1]]["periods"]) == 1 and by[ws[0]]["hours"] == 2.5


def test_back_to_not_started_clears_periods(client, admin_h, teams, ws):
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start = now - 4 * H
    t = make(client, admin_h, teams, ws, status="in_progress", start_at=iso(start))
    client.put(f"/api/tasks/{t['id']}/segment", headers=admin_h, json={
        "start_at": iso(start), "lead_worker_id": ws[0], "worker_ids": [ws[1], ws[2]],
        "periods": {str(ws[1]): [{"start_at": iso(start + H), "end_at": None}]}})
    assert client.post(f"/api/tasks/{t['id']}/status", headers=admin_h, json={"status": "not_started"}).status_code == 200
    with SessionLocal() as db:
        assert work_periods.load(db, [t["id"]]) == {}
