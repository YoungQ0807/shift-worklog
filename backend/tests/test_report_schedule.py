"""AI 定期报表（日报 / 周报 / 月报）和发到飞书。"""

import json
import uuid
from datetime import date, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app import analysis, feishu, report_schedule, translation_service
from app.config import get_settings
from app.db import SessionLocal
from app.models import AiReport, AuditLog

from .conftest import login

HOOK = "https://open.feishu.cn/open-apis/bot/v2/hook/abcd-1234-efgh"


class Fake:
    """同一个假网络：DeepSeek 回报告，飞书记下收到的消息。"""

    def __init__(self):
        self.llm_status = 200
        self.feishu = []
        self.feishu_reply = {"code": 0, "msg": "success"}

    def __call__(self, request):
        if request.url.host == "open.feishu.cn":
            self.feishu.append(json.loads(request.content))
            return httpx.Response(200, json=self.feishu_reply)
        if self.llm_status != 200:
            return httpx.Response(self.llm_status, text="boom")
        content = json.dumps({"summary": "Busy day", "points": [{"level": "warn", "text": "One task open"}],
                              "recommendations": [{"priority": "high", "text": "Assign the open task"}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}], "usage": {}})


@pytest.fixture
def net(monkeypatch):
    f = Fake()
    monkeypatch.setattr(get_settings(), "deepseek_api_key", "test-key")
    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(f)))
    monkeypatch.setattr(analysis.time, "sleep", lambda _: None)
    # 别的测试会建别的车间：这里只看 1 班所在的默认车间
    from app.models import Team
    with SessionLocal() as db:
        dept = db.scalar(select(Team.department_id).where(Team.code == "T1"))
    monkeypatch.setattr(report_schedule, "departments_with_teams", lambda db: [dept])
    return f


@pytest.fixture
def schedule(client, admin_h):
    """测完把设置、飞书地址恢复成默认（关）。"""
    yield lambda **kw: client.put("/api/analysis/schedule", headers=admin_h, json={
        k: {"enabled": False, "time": "07:30", "lang": "zh", "feishu": False} | kw.get(k, {})
        for k in report_schedule.KINDS} | {"mask_names": False})
    client.put("/api/analysis/schedule", headers=admin_h, json={
        k: {"enabled": False} for k in report_schedule.KINDS})
    client.put("/api/analysis/feishu", headers=admin_h, json={"url": ""})


@pytest.fixture(scope="module")
def task_day(client):
    h1 = login(client, "t1_leader1", "t1_leader1")  # 不用 3 班：test_analysis 按 3 班的任务数核对
    r = client.post("/api/tasks", headers=h1, json={
        "client_id": str(uuid.uuid4()), "lang": "en", "content": "Daily report pump check",
        "recorded_at": "2026-11-21T10:00:00+01:00"})
    assert r.status_code == 201, r.text
    return date.fromisoformat(r.json()["shift_date"])


def test_due_period():
    p = report_schedule.due_period
    assert p("daily", "07:30", datetime(2026, 12, 15, 7, 29)) == (date(2026, 12, 13), date(2026, 12, 13))
    assert p("daily", "07:30", datetime(2026, 12, 15, 7, 30)) == (date(2026, 12, 14), date(2026, 12, 14))
    # 2026-12-14 是周一
    assert p("weekly", "07:30", datetime(2026, 12, 14, 7, 0)) == (date(2026, 11, 30), date(2026, 12, 6))
    assert p("weekly", "07:30", datetime(2026, 12, 14, 8, 0)) == (date(2026, 12, 7), date(2026, 12, 13))
    assert p("weekly", "07:30", datetime(2026, 12, 17, 3, 0)) == (date(2026, 12, 7), date(2026, 12, 13))
    assert p("monthly", "07:30", datetime(2026, 12, 1, 7, 0)) == (date(2026, 10, 1), date(2026, 10, 31))
    assert p("monthly", "07:30", datetime(2026, 12, 1, 9, 0)) == (date(2026, 11, 1), date(2026, 11, 30))
    assert p("monthly", "07:30", datetime(2027, 1, 20, 9, 0)) == (date(2026, 12, 1), date(2026, 12, 31))


def test_only_admin(client, leader_h):
    assert client.get("/api/analysis/schedule", headers=leader_h).status_code == 403
    assert client.put("/api/analysis/feishu", headers=leader_h, json={"url": HOOK}).status_code == 403
    assert client.post("/api/analysis/feishu/test", headers=leader_h, json={}).status_code == 403


def test_default_off_and_switch(client, admin_h, net, schedule, task_day):
    s = client.get("/api/analysis/schedule", headers=admin_h).json()
    assert not any(v["enabled"] for v in s["reports"].values()) and not s["feishu"]["configured"]
    now = datetime.combine(task_day, datetime.min.time()).replace(hour=23)  # 当天还没到第二天 07:30
    assert report_schedule.run_due((now + timedelta(days=1)).replace(hour=9)) == 0  # 都关着：不生成
    # 打开日报（不发飞书）
    assert schedule(daily={"enabled": True}).status_code == 200
    assert report_schedule.run_due((now + timedelta(days=1)).replace(hour=9)) >= 1
    with SessionLocal() as db:
        rows = db.scalars(select(AiReport).where(AiReport.kind == "daily", AiReport.start == task_day)).all()
    assert rows and all(r.status == "done" and r.end == task_day and r.created_by is None
                        and r.feishu_status is None for r in rows)
    assert report_schedule.run_due((now + timedelta(days=1)).replace(hour=10)) == 0  # 同一期不重复
    # 关掉就不再生成
    schedule(daily={"enabled": False})
    assert report_schedule.run_due((now + timedelta(days=2)).replace(hour=9)) == 0
    listed = client.get("/api/analysis", headers=admin_h).json()
    assert any(r["kind"] == "daily" and r["created_by_name"] == "" for r in listed)


def test_feishu_settings_and_send(client, admin_h, net, schedule, task_day):
    for bad in ("http://open.feishu.cn/open-apis/bot/v2/hook/x", "https://evil.example/open-apis/bot/v2/hook/x",
                "https://open.feishu.cn/other", "https://open.feishu.cn/open-apis/bot/v2/hook/"):
        assert client.put("/api/analysis/feishu", headers=admin_h, json={"url": bad}).status_code == 400
    r = client.put("/api/analysis/feishu", headers=admin_h, json={"url": HOOK, "secret": "s3cret"})
    assert r.status_code == 200 and r.json()["feishu"] == {"configured": True, "hint": "…efgh", "has_secret": True}
    assert HOOK not in json.dumps(client.get("/api/analysis/schedule", headers=admin_h).json())
    with SessionLocal() as db:
        logged = db.scalars(select(AuditLog).where(AuditLog.entity == "feishu_webhook")).all()
        assert logged and all(HOOK not in str(a.new_value) + str(a.extra) and "s3cret" not in str(a.new_value) + str(a.extra) for a in logged)
    # 测试消息带签名
    assert client.post("/api/analysis/feishu/test", headers=admin_h, json={"lang": "zh"}).status_code == 204
    msg = net.feishu[-1]
    assert msg["sign"] == feishu._sign("s3cret", int(msg["timestamp"]))
    assert msg["content"]["post"]["zh_cn"]["title"] == "测试消息"
    # 飞书报错（例如签名不对）→ 502，页面上显示原因
    net.feishu_reply = {"code": 19021, "msg": "sign match fail"}
    r = client.post("/api/analysis/feishu/test", headers=admin_h, json={})
    assert r.status_code == 502 and "feishu 200 code=19021: sign match fail" in r.json()["detail"]
    net.feishu_reply = {}
    assert client.post("/api/analysis/feishu/test", headers=admin_h, json={"lang": "zh"}).status_code == 502
    net.feishu_reply = {"code": 0}

    # 周报：开了「发到飞书」→ 生成完自动发
    schedule(weekly={"enabled": True, "feishu": True, "lang": "en"})
    monday = task_day + __import__("datetime").timedelta(days=7 - task_day.weekday())
    sent_before = len(net.feishu)
    assert report_schedule.run_due(datetime.combine(monday, datetime.min.time()).replace(hour=8)) >= 1
    with SessionLocal() as db:
        rep = db.scalars(select(AiReport).where(AiReport.kind == "weekly").order_by(AiReport.id.desc())).first()
    assert rep.status == "done" and rep.feishu_status == "sent" and rep.lang == "en"
    post = net.feishu[sent_before]["content"]["post"]["zh_cn"]
    assert "Weekly report" in post["title"] and rep.start.isoformat() in post["title"]
    flat = json.dumps(post["content"], ensure_ascii=False)
    assert "Busy day" in flat and "⚠️ One task open" in flat and "[High] Assign the open task" in flat
    # 手动重发
    r = client.post(f"/api/analysis/{rep.id}/feishu", headers=admin_h)
    assert r.status_code == 200 and r.json()["feishu_status"] == "sent" and len(net.feishu) == sent_before + 2


def test_failed_report_still_notifies(client, admin_h, net, schedule, task_day):
    client.put("/api/analysis/feishu", headers=admin_h, json={"url": HOOK})
    schedule(monthly={"enabled": True, "feishu": True})
    net.llm_status = 500
    first = task_day.replace(day=1)
    nxt = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
    assert report_schedule.run_due(datetime.combine(nxt, datetime.min.time()).replace(hour=8)) >= 1
    with SessionLocal() as db:
        rep = db.scalars(select(AiReport).where(AiReport.kind == "monthly").order_by(AiReport.id.desc())).first()
    assert rep.status == "failed" and rep.feishu_status == "sent"
    assert "Retry" not in json.dumps(net.feishu[-1], ensure_ascii=False)  # 中文
    assert "重试" in json.dumps(net.feishu[-1], ensure_ascii=False)
    assert "sign" not in net.feishu[-1]  # 没设密钥就不签名


def test_empty_period_message(client, admin_h, net):
    """这一期没有任务：飞书里说「没有任务」，不说「失败、请重试」。"""
    with SessionLocal() as db:
        rep = AiReport(kind="daily", start=date(2020, 1, 1), end=date(2020, 1, 1), lang="zh",
                       status="failed", error="no tasks in the selected period")
        db.add(rep)
        db.flush()
        _, lines = report_schedule.message(db, rep)
        db.rollback()
    flat = json.dumps(lines, ensure_ascii=False)
    assert "没有任务记录" in flat and "重试" not in flat
