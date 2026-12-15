import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import select

from app import inspection_service, translation_service
from app.config import get_settings
from app.db import SessionLocal
from app.models import InspectionRun, InspectionTemplate, Task


@pytest.fixture(scope="module")
def teams(client, admin_h):
    return {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}


def _mk(client, h, **kw):
    body = {"name": "球磨机巡检", "content": "巡检 1# 球磨机：油温、振动、异响", "lang": "zh", "kind": "daily",
            "at_time": "08:00", "start_date": "2026-11-01"} | kw
    return client.post("/api/inspections", headers=h, json=body)


def _force_due(iid, when):
    with SessionLocal() as db:
        db.get(InspectionTemplate, iid).next_run_at = when
        db.commit()


def test_permissions_and_validation(client, admin_h, leader_h, teams):
    assert _mk(client, leader_h).status_code == 403  # 班长不能建「派给在班班组」的
    assert _mk(client, leader_h, assign="fixed", team_id=teams["T2"]).status_code == 403  # 也不能派给别的班组
    assert client.get("/api/inspections", headers=leader_h).status_code == 200
    assert _mk(client, admin_h, kind="weekly").status_code == 400          # 没选周几
    assert _mk(client, admin_h, kind="monthly", month_days=[32]).status_code == 400
    assert _mk(client, admin_h, kind="shift", shift_kinds=["evening"]).status_code == 400
    assert _mk(client, admin_h, assign="fixed").status_code == 400         # 没选班组


def test_preview(client, admin_h, teams):
    r = client.post("/api/inspections/preview", headers=admin_h, json={
        "name": "x", "content": "x", "kind": "shift", "shift_kinds": ["night"], "assign": "fixed",
        "team_id": teams["T1"], "start_date": "2026-11-01"}).json()
    assert len(r) == 5 and all(o["at"].endswith("23:00:00") and o["team_id"] == teams["T1"] for o in r)
    assert all(o["shift_kind"] == "night" for o in r)


def test_due_creates_task_and_advances(client, admin_h, leader_h, teams):
    t = _mk(client, admin_h).json()
    assert t["next_run_at"] and t["runs"] == 0
    # 用真正的上一次（最近一个已过的 08:00）：随便取「5 分钟前」的话，08:00～08:05 之间跑测试会多算一次错过的
    now_local = inspection_service.to_local(datetime.now(timezone.utc))
    last = now_local.replace(hour=8, minute=0, second=0, microsecond=0)
    if last > now_local:
        last -= timedelta(days=1)
    _force_due(t["id"], inspection_service.to_utc(last))
    assert inspection_service.run_due() == 1
    assert inspection_service.run_due() == 0  # 再跑一次不重复
    with SessionLocal() as db:
        runs = db.scalars(select(InspectionRun).where(InspectionRun.template_id == t["id"])).all()
        assert [r.status for r in runs] == ["created"]
        task = db.get(Task, runs[0].task_id)
        tpl = db.get(InspectionTemplate, t["id"])
        nxt = tpl.next_run_at if tpl.next_run_at.tzinfo else tpl.next_run_at.replace(tzinfo=timezone.utc)
        assert nxt > datetime.now(timezone.utc)
    got = client.get(f"/api/tasks/{task.id}", headers=leader_h).json()
    assert got["inspection_name"] == "球磨机巡检" and got["content"]["zh"].startswith("巡检 1#")
    assert got["status"] == "not_started"
    hist = client.get(f"/api/tasks/{task.id}/history", headers=admin_h).json()
    assert hist[0]["action"] == "auto_create" and hist[0]["user_id"] is None


def test_catch_up_only_latest(client, admin_h):
    t = _mk(client, admin_h, name="追补测试").json()
    _force_due(t["id"], datetime.now(timezone.utc) - timedelta(days=4, hours=1))  # 错过 5 次左右
    assert inspection_service.run_due() == 1
    with SessionLocal() as db:
        st = [r.status for r in db.scalars(select(InspectionRun).where(InspectionRun.template_id == t["id"])
                                           .order_by(InspectionRun.occurrence_at))]
    assert st[-1] == "created" and set(st[:-1]) == {"skipped"} and len(st) >= 4
    assert client.get(f"/api/inspections/{t['id']}/runs", headers=admin_h).json()[0]["status"] == "created"


def test_duplicate_occurrence_is_not_created_twice(client, admin_h):
    t = _mk(client, admin_h, name="重复测试").json()
    when = datetime.now(timezone.utc).replace(second=0, microsecond=0) - timedelta(minutes=2)
    _force_due(t["id"], when)
    with SessionLocal() as db:  # 模拟另一个进程已经派过这一次
        db.add(InspectionRun(template_id=t["id"], occurrence_at=when, status="created"))
        db.commit()
    assert inspection_service.run_due() == 0
    with SessionLocal() as db:
        assert db.scalar(select(Task).where(Task.inspection_id == t["id"])) is None


def test_fixed_team_with_workers_and_run_now(client, admin_h, teams):
    w = client.post("/api/workers", headers=admin_h, json={"name": "Insp Worker", "team_id": teams["T4"]}).json()
    t = _mk(client, admin_h, name="4班配电室", assign="fixed", team_id=teams["T4"], worker_ids=[w["id"]],
            kind="weekly", weekdays=[0, 2, 4]).json()
    r = client.post(f"/api/inspections/{t['id']}/run-now", headers=admin_h).json()
    assert r["status"] == "manual" and r["team_id"] == teams["T4"]
    task = client.get(f"/api/tasks/{r['task_id']}", headers=admin_h).json()
    assert task["team_id"] == teams["T4"] and [x["name"] for x in task["workers"]] == ["Insp Worker"]
    assert client.delete(f"/api/inspections/{t['id']}", headers=admin_h).status_code == 409  # 有记录不能删
    body = {k: t[k] for k in ("name", "content", "lang", "kind", "at_time", "every_n", "weekdays", "month_days",
                              "shift_kinds", "start_date", "assign", "team_id", "worker_ids")}
    off = client.put(f"/api/inspections/{t['id']}", headers=admin_h, json=body | {"enabled": False}).json()
    assert off["enabled"] is False and off["next_run_at"] is None
    logs = client.get("/api/audit", headers=admin_h, params={"entity": "inspection", "entity_id": str(t["id"])}).json()["items"]
    assert any(l["field"] == "enabled" for l in logs)


def test_translation_reused(client, admin_h, leader_h, monkeypatch):
    calls = []

    def llm(request):
        body = json.loads(request.content)
        calls.append(body)
        text = body["messages"][-1]["content"]
        out = {"source_lang": "zh", "zh": text, "sr": "Pregled mlina", "en": "Mill inspection"}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(out, ensure_ascii=False)}}]})
    monkeypatch.setattr(get_settings(), "deepseek_api_key", "k")
    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(llm)))
    t = _mk(client, admin_h, name="翻译复用", content="巡检 2# 球磨机").json()
    a = client.post(f"/api/inspections/{t['id']}/run-now", headers=admin_h).json()
    b = client.post(f"/api/inspections/{t['id']}/run-now", headers=admin_h).json()
    assert len(calls) == 1  # 第二次直接复用译文
    tb = client.get(f"/api/tasks/{b['task_id']}", headers=leader_h).json()
    assert tb["content"]["sr"] == "Pregled mlina" and tb["translation_status"] == "done"
    assert a["task_id"] != b["task_id"]


def test_leader_manages_own_team(client, admin_h, leader_h, teams):
    r = _mk(client, leader_h, name="班长建的", assign="fixed", team_id=teams["T1"])
    assert r.status_code == 201 and r.json()["can_edit"] is True
    iid = r.json()["id"]
    body = {k: r.json()[k] for k in ("name", "content", "lang", "kind", "at_time", "start_date", "assign", "team_id")}
    assert client.put(f"/api/inspections/{iid}", headers=leader_h, json=body | {"at_time": "09:00"}).status_code == 200
    # 不能改成派给别的班组
    assert client.put(f"/api/inspections/{iid}", headers=leader_h, json=body | {"team_id": teams["T2"]}).status_code == 403
    # 管理员建的「在班班组」巡查项：班长能看不能改
    other = _mk(client, admin_h, name="管理员建的").json()
    mine = {x["id"]: x for x in client.get("/api/inspections", headers=leader_h).json()}
    assert mine[other["id"]]["can_edit"] is False and mine[iid]["can_edit"] is True
    assert client.post(f"/api/inspections/{other['id']}/run-now", headers=leader_h).status_code == 403
    assert client.delete(f"/api/inspections/{other['id']}", headers=leader_h).status_code == 403
    assert client.delete(f"/api/inspections/{iid}", headers=leader_h).status_code == 204


def test_yearly(client, admin_h, teams, monkeypatch):
    # 把「现在」固定在 2026-06-01：预览和下次派发都从「现在」往后算，不固定的话测试会跟着真实日期失败
    # （以前起算日期写 2026-01-01，到 2026-11-30 09:00 以后第一条就过去了）
    from app.routers import inspections as inspections_router

    fixed = lambda: datetime(2026, 6, 1, 12, tzinfo=timezone.utc)
    for m in (inspection_service, inspections_router):
        monkeypatch.setattr(m, "utcnow", fixed)
    base = {"name": "x", "content": "x", "kind": "yearly", "at_time": "09:00", "start_date": "2030-01-01"}
    assert client.post("/api/inspections/preview", headers=admin_h, json=base).status_code == 400  # 没选日期
    assert client.post("/api/inspections/preview", headers=admin_h, json=base | {"year_dates": ["02-30"]}).status_code == 400
    r = client.post("/api/inspections/preview", headers=admin_h, json=base | {"year_dates": ["3-15", "11-30"]}).json()
    assert [o["at"][:10] for o in r] == ["2030-03-15", "2030-11-30", "2031-03-15", "2031-11-30", "2032-03-15"]
    # 每 2 年一次（从起算日期的年份算），02-29 在平年按 02-28
    r = client.post("/api/inspections/preview", headers=admin_h,
                    json=base | {"year_dates": ["02-29"], "every_n": 2, "start_date": "2031-01-01"}).json()
    assert [o["at"][:10] for o in r][:3] == ["2031-02-28", "2033-02-28", "2035-02-28"]
    t = _mk(client, admin_h, kind="yearly", year_dates=["12-31"], start_date="2030-01-01").json()
    assert t["year_dates"] == ["12-31"] and t["next_run_at"].startswith("2030-12-31")


def test_ten_day_preview_and_persistence(client, admin_h, teams, monkeypatch):
    from app.routers import inspections as inspections_router

    for m in (inspection_service, inspections_router):
        monkeypatch.setattr(m, "utcnow", lambda: datetime(2026, 6, 1, 12, tzinfo=timezone.utc))
    body = {"name": "每旬检查", "content": "检查接线", "kind": "ten_day", "at_time": "09:45",
            "start_date": "2030-02-12", "every_n": 7, "assign": "fixed", "team_id": teams["T1"]}
    preview = client.post("/api/inspections/preview", headers=admin_h, json=body)
    assert preview.status_code == 200, preview.text
    assert [o["at"] for o in preview.json()] == [
        "2030-02-21T09:45:00", "2030-03-01T09:45:00", "2030-03-11T09:45:00",
        "2030-03-21T09:45:00", "2030-04-01T09:45:00",
    ]
    response = client.post("/api/inspections", headers=admin_h, json=body)
    assert response.status_code == 201, response.text
    template = response.json()
    assert template["kind"] == "ten_day" and template["every_n"] == 1
    assert template["at_time"] == "09:45:00" and template["start_date"] == "2030-02-12"
    next_at = datetime.fromisoformat(template["next_run_at"].replace("Z", "+00:00"))
    assert inspection_service.to_local(next_at) == datetime(2030, 2, 21, 9, 45)


def test_inspection_with_sub_items_creates_project(client, admin_h, leader_h, teams):
    """有小项目的巡查：每次派发生成一个项目，小项目是子项目（没指定就给这次派给的班组）；第二次直接复制译文。"""
    w = client.post("/api/workers", headers=admin_h, json={"name": "Insp Sub W", "team_id": teams["T2"]}).json()
    body = {"name": "每周电气巡检", "content": "", "lang": "zh", "kind": "daily", "at_time": "08:00", "start_date": "2026-11-01",
            "assign": "fixed", "team_id": teams["T1"], "transferable": False,
            "sub_items": [{"content": "1# 变压器油温"}, {"content": "2# 配电柜", "team_id": teams["T3"]},
                          {"content": "电缆沟", "worker_id": w["id"]}]}
    assert _mk(client, admin_h, **(body | {"sub_items": []})).status_code == 400  # 没小项目时内容必填
    # 班长：小项目不能指定别的班组
    assert client.post("/api/inspections", headers=leader_h, json=body).status_code == 403
    t = client.post("/api/inspections", headers=admin_h, json=body).json()
    assert len(t["sub_items"]) == 3 and t["transferable"] is False
    run = client.post(f"/api/inspections/{t['id']}/run-now", headers=admin_h).json()
    assert run["project_id"] and run["task_id"] is None
    p = client.get(f"/api/projects/{run['project_id']}", headers=admin_h).json()
    assert p["name"]["zh"] == "每周电气巡检" and p["total"] == 3 and not p["transferable"] and p["team_id"] == teams["T1"]
    by = {s["content"]["zh"]: s for s in p["subs"]}
    assert by["1# 变压器油温"]["team_id"] == teams["T1"] and by["2# 配电柜"]["team_id"] == teams["T3"]
    assert by["电缆沟"]["lead"]["id"] == w["id"] and by["电缆沟"]["team_id"] == teams["T2"]
    assert all(s["inspection_id"] == t["id"] for s in p["subs"])
    # 第二次派发：上一次已翻译好的直接复制
    with SessionLocal() as db:
        for x in db.scalars(select(Task).where(Task.project_id == run["project_id"])):
            x.content_sr, x.content_en, x.translation_status = "SR " + x.content_zh, "EN " + x.content_zh, "done"
        from app.models import Project
        pr = db.get(Project, run["project_id"])
        pr.name_sr, pr.name_en, pr.translation_status = "Nedeljni", "Weekly", "done"
        db.commit()
    run2 = client.post(f"/api/inspections/{t['id']}/run-now", headers=admin_h).json()
    p2 = client.get(f"/api/projects/{run2['project_id']}", headers=admin_h).json()
    assert p2["name"]["en"] == "Weekly" and all(s["translation_status"] == "done" and s["content"]["en"].startswith("EN ") for s in p2["subs"])


def test_plan_days_give_each_run_its_own_duration(client, admin_h, teams):
    """巡查项设了「预计工期 N 天」：每次派发的任务 / 项目（含子项目）都带 N 天工期，从派发当天算第 1 天；
    超过普通的超时小时数也不报警，到期后才报（用户 2026-12-10）。不设的照旧是普通工作。"""
    from app import planning_service

    assert _mk(client, admin_h, plan_days=0).status_code == 422
    plain = _mk(client, admin_h, name="普通巡检").json()
    assert plain["plan_days"] is None
    single = _mk(client, admin_h, name="大检查", plan_days=7).json()
    assert single["plan_days"] == 7
    items = _mk(client, admin_h, name="行车周检", content="", plan_days=5, assign="fixed", team_id=teams["T1"],
                sub_items=[{"content": "50/10 吨行车"}, {"content": "20/5 吨行车"}]).json()
    open_items = _mk(client, admin_h, name="停送电", content="", plan_days=3, assign="fixed", team_id=teams["T1"],
                     open_items=True).json()

    def run(t):
        r = client.post(f"/api/inspections/{t['id']}/run-now", headers=admin_h)
        assert r.status_code == 200, r.text
        return r.json()

    plain_task = run(plain)["task_id"]
    task_id = run(single)["task_id"]
    project_id = run(items)["project_id"]
    open_project = run(open_items)["project_id"]
    with SessionLocal() as db:
        assert db.get(Task, plain_task).work_plan_id is None
        task = db.get(Task, task_id)
        assert task.work_plan.mode == "duration" and task.work_plan.days == 7
        subs = list(db.scalars(select(Task).where(Task.project_id == project_id)))
        assert len(subs) == 2 and {s.work_plan.days for s in subs} == {5}
        assert len({s.work_plan_id for s in subs}) == 1  # 子项目共用项目的那一份
        from app.models import Project
        assert db.get(Project, project_id).work_plan.days == 5
        assert db.get(Project, open_project).work_plan.days == 3
        later = planning_service.aware(task.chain_started_at) + timedelta(hours=30)
        assert not planning_service.is_overdue(task, later, 24, 3)  # 普通工作 24 小时就报警了
        assert planning_service.is_overdue(task, planning_service.aware(task.work_plan.due_at), 24, 3)
    # 两次派发各有各的工期，不共用
    again = run(single)["task_id"]
    with SessionLocal() as db:
        assert db.get(Task, again).work_plan_id != db.get(Task, task_id).work_plan_id
    # 改回普通工作：以后派发的不带工期，已经派出去的不变
    body = {k: v for k, v in single.items() if k in ("name", "content", "lang", "enabled", "kind", "at_time", "every_n",
            "weekdays", "month_days", "year_dates", "shift_kinds", "start_date", "assign", "team_id", "worker_ids",
            "sub_items", "transferable", "open_items")} | {"plan_days": None}
    assert client.put(f"/api/inspections/{single['id']}", headers=admin_h, json=body).json()["plan_days"] is None
    third = run(single)["task_id"]
    with SessionLocal() as db:
        assert db.get(Task, third).work_plan_id is None and db.get(Task, task_id).work_plan.days == 7


def test_lead_minutes_dispatch_early_into_the_starting_shift(client, admin_h, teams, monkeypatch):
    """提前显示（用户 2026-12-14）：每周一 07:00、提前 30 分钟 → 06:30 派发，任务归 07:00 那个白班（2班），
    不归 06:30 还在上的夜班（4班），所以 06:45 交接班时白班就能看到，也不会 07:30 再被自动移交一次。"""
    from app.routers import inspections as inspections_router

    clock = {"now": datetime(2026, 12, 13, 12, tzinfo=timezone.utc)}  # 周日中午
    for m in (inspection_service, inspections_router):
        monkeypatch.setattr(m, "utcnow", lambda: clock["now"])
    body = {"name": "行车周检", "content": "", "kind": "weekly", "weekdays": [0], "at_time": "07:00",
            "start_date": "2026-12-01", "lead_minutes": 30,
            "sub_items": [{"content": "50/10 吨行车"}, {"content": "20/5 吨行车"}]}
    assert _mk(client, admin_h, **(body | {"lead_minutes": 721})).status_code == 422
    prev = client.post("/api/inspections/preview", headers=admin_h, json=body).json()
    assert prev[0]["at"].startswith("2026-12-14T07:00") and prev[0]["show_at"].startswith("2026-12-14T06:30")
    assert prev[0]["shift_kind"] == "day" and prev[0]["team_id"] == teams["T2"]
    t = _mk(client, admin_h, **body).json()
    assert t["lead_minutes"] == 30
    assert t["next_run_at"].startswith("2026-12-14T05:30")  # 贝尔格莱德冬令时 06:30 = UTC 05:30

    def runs():
        with SessionLocal() as db:
            return db.scalars(select(InspectionRun).where(InspectionRun.template_id == t["id"])).all()

    clock["now"] = datetime(2026, 12, 14, 5, 29, tzinfo=timezone.utc)  # 06:29 还没到
    inspection_service.run_due()
    assert runs() == []
    clock["now"] = datetime(2026, 12, 14, 5, 31, tzinfo=timezone.utc)  # 06:31 派发
    inspection_service.run_due()
    inspection_service.run_due()  # 不重复
    rs = runs()
    assert len(rs) == 1 and rs[0].status == "created"
    assert rs[0].occurrence_at.replace(tzinfo=timezone.utc) == datetime(2026, 12, 14, 6, tzinfo=timezone.utc)  # 记的是 07:00
    with SessionLocal() as db:
        subs = list(db.scalars(select(Task).where(Task.project_id == rs[0].project_id)))
        assert len(subs) == 2
        assert {(s.team_id, str(s.shift_date), s.shift_kind) for s in subs} == {(teams["T2"], "2026-12-14", "day")}
        nxt = db.get(InspectionTemplate, t["id"]).next_run_at
        assert nxt.replace(tzinfo=timezone.utc) == datetime(2026, 12, 21, 5, 30, tzinfo=timezone.utc)  # 下周一 06:30
