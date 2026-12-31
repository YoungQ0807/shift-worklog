import json
import re
import uuid

import httpx
import pytest

from sqlalchemy import func, select

from app import analysis, translation_service
from app.config import get_settings
from app.db import SessionLocal
from app.models import AiReport, AuditLog

from .conftest import login

# 日期按今天算：建任务只认 30 天内的 recorded_at（routers/tasks.py），写死的日期过一个月测试就失效
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

_TZ = ZoneInfo("Europe/Belgrade")
DAY = date.today() - timedelta(days=5)
START, END = (DAY - timedelta(days=20)).isoformat(), (DAY + timedelta(days=2)).isoformat()


def _team_shifts(team_id):
    from app.models import Team
    with SessionLocal() as db:
        t = db.get(Team, team_id)
        d, n = date.fromisoformat(START), 0
        while d <= date.fromisoformat(END):
            n += t.pattern[(d - t.cycle_start).days % len(t.pattern)] in ("day", "middle", "night")
            d += timedelta(days=1)
        return n


def _at(h, m=0):
    return datetime(DAY.year, DAY.month, DAY.day, h, m, tzinfo=_TZ).isoformat()



class FakeLLM:
    def __init__(self):
        self.bodies = []
        self.status = 200
        self.reply = None  # 可选：按请求内容生成报告文字（测试假名化用）

    def __call__(self, request):
        body = json.loads(request.content)
        self.bodies.append(body)
        if self.status != 200:
            return httpx.Response(self.status, text="boom")
        content = self.reply(body) if self.reply else json.dumps({"summary": "OK", "points": [{"level": "good", "text": "Two tasks done"}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}],
                                         "usage": {"prompt_tokens": 1200, "completion_tokens": 300}})


@pytest.fixture
def llm(monkeypatch):
    f = FakeLLM()
    monkeypatch.setattr(get_settings(), "deepseek_api_key", "test-key")
    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(f)))
    monkeypatch.setattr(analysis, "start_in_background", analysis.run_report)  # 测试里同步执行
    monkeypatch.setattr(analysis.time, "sleep", lambda _: None)
    return f


@pytest.fixture
def masked(client, admin_h):
    """打开「发给 AI 前隐去人名」（默认关：用户 2026-12-15 要求用真名）。"""
    s = client.get("/api/analysis/schedule", headers=admin_h).json()
    assert s["mask_names"] is False
    assert client.put("/api/analysis/schedule", headers=admin_h,
                      json=s["reports"] | {"mask_names": True}).status_code == 200
    yield
    client.put("/api/analysis/schedule", headers=admin_h, json=s["reports"] | {"mask_names": False})


@pytest.fixture(scope="module")
def data(client, admin_h):
    """3 班：两个人，其中一人做了 2 条有工时的任务，另一人 0 条；还有一条没人参与的任务。"""
    teams = {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}
    ws = client.post("/api/workers/bulk", headers=admin_h, json={"names": ["An Busy", "An Idle"], "team_id": teams["T3"]}).json()
    h3 = login(client, "t3_leader1", "t3_leader1")
    mk = lambda **kw: client.post("/api/tasks", headers=h3, json={"client_id": str(uuid.uuid4()), "lang": "en",
                                                                 "recorded_at": _at(10)} | kw).json()
    first = mk(kind="fault", content="Replace idler", worker_ids=[ws[0]["id"]], status="done",
       start_at=_at(8), end_at=_at(11))
    mk(kind="inspection", content="Check pump seal", worker_ids=[ws[0]["id"]], status="done",
       start_at=_at(10), end_at=_at(11, 30))  # 与第一条重叠 1 小时，任务合计 4.5，个人 3.5
    mk(content="Clean thickener launder")
    added = client.post("/api/overtime", headers=admin_h, json={
        "day": first["shift_date"], "shift_kind": "day", "worker_ids": [ws[0]["id"]], "until": "17:00",
    })
    assert added.status_code == 201, added.text
    return {"team": teams["T3"], "busy": ws[0]["name"], "idle": ws[1]["name"], "shift_day": first["shift_date"]}


def test_permissions(client, leader_h):
    assert client.get("/api/analysis", headers=leader_h).status_code == 403
    assert client.post("/api/analysis", headers=leader_h, json={"start": START, "end": END}).status_code == 403


def test_report_flow(client, admin_h, llm, data, masked):
    r = client.post("/api/analysis", headers=admin_h,
                    json={"start": START, "end": END, "team_id": data["team"], "lang": "sr"})
    assert r.status_code == 201
    rep = client.get(f"/api/analysis/{r.json()['id']}", headers=admin_h).json()
    assert rep["status"] == "done" and rep["has_html"] and rep["report_md"].startswith("## Rezime")
    assert rep["usage"] == {"prompt_tokens": 1200, "completion_tokens": 300}
    # 统计由程序算
    people = {p["name"]: p for p in rep["stats"]["people"]}
    busy, idle = people[data["busy"]], people[data["idle"]]
    assert busy["tasks"] == 2 and busy["done"] == 2 and busy["task_hours"] == 3.5
    # 应上班次 = 这段时间里 3 班循环里不休息的天数（按班组自己的循环算，和日期无关）
    shifts = _team_shifts(data["team"])
    assert busy["present_shifts"] == busy["scheduled_shifts"] == shifts
    assert busy["overtime_hours"] == 2
    assert busy["hours_per_present_shift"] == round(3.5 / shifts, 2)
    assert idle["tasks"] == 0 and idle["task_hours"] == 0
    team = rep["stats"]["teams"][0]
    daily = rep["stats"]["daily"]
    assert len(daily) == (date.fromisoformat(END) - date.fromisoformat(START)).days + 1
    shift_day = data["shift_day"]
    assert next(row for row in daily if row["date"] == shift_day) == {
        "date": shift_day, "tasks": 3, "done": 2, "task_hours": 4.5, "overtime_hours": 2,
    }
    assert daily[0]["tasks"] == 0
    assert rep["stats"]["kinds"]["fault"] >= 1 and rep["stats"]["kinds"]["inspection"] >= 1
    assert sum(rep["stats"]["kinds"].values()) == rep["stats"]["totals"]["tasks"]
    assert team["tasks"] >= 3 and team["tasks_without_workers"] >= 1
    assert data["idle"] in team["members_present_but_no_tasks"]
    # 发给模型的请求：分析模型、不带关闭思考参数、塞语、统计 JSON
    body = llm.bodies[-1]
    assert body["model"] == "deepseek-v4-pro" and body["thinking"] == {"type": "enabled"}
    assert body["response_format"] == {"type": "json_object"}
    assert "srpski" in body["messages"][0]["content"]
    sent = json.loads(body["messages"][1]["content"].split("\n", 1)[1])
    # 假名化：发出去的只有代号，数字和本地统计一样；本地存的统计照样是真名
    assert [p["name"] for p in sent["people"]] == [f"PERSON_{i:02d}" for i in range(1, len(sent["people"]) + 1)]
    strip = lambda p: {k: v for k, v in p.items() if k not in ("name", "sample_tasks")}
    assert [strip(p) for p in sent["people"]] == [strip(p) for p in rep["stats"]["people"]]
    raw = body["messages"][1]["content"]
    assert data["busy"] not in raw and data["idle"] not in raw
    assert client.get("/api/analysis", headers=admin_h).json()[0]["id"] == rep["id"]


def test_failure_and_retry(client, admin_h, llm, data):
    llm.status = 401
    r = client.post("/api/analysis", headers=admin_h, json={"start": START, "end": END}).json()
    rep = client.get(f"/api/analysis/{r['id']}", headers=admin_h).json()
    assert rep["status"] == "failed" and "401" in rep["error"]
    assert len(llm.bodies) == 1  # 4xx 不重试
    llm.status = 200
    assert client.post(f"/api/analysis/{r['id']}/retry", headers=admin_h).status_code == 200
    assert client.get(f"/api/analysis/{r['id']}", headers=admin_h).json()["status"] == "done"
    assert client.post(f"/api/analysis/{r['id']}/retry", headers=admin_h).status_code == 409


def test_server_error_retried_once(client, admin_h, llm, data):
    llm.status = 503
    r = client.post("/api/analysis", headers=admin_h, json={"start": START, "end": END}).json()
    assert client.get(f"/api/analysis/{r['id']}", headers=admin_h).json()["status"] == "failed"
    assert len(llm.bodies) == 2


def test_empty_period_and_validation(client, admin_h, llm):
    r = client.post("/api/analysis", headers=admin_h, json={"start": "2025-01-01", "end": "2025-01-31"}).json()
    rep = client.get(f"/api/analysis/{r['id']}", headers=admin_h).json()
    assert rep["status"] == "failed" and "no tasks" in rep["error"] and llm.bodies == []
    assert client.post("/api/analysis", headers=admin_h, json={"start": "2026-01-01", "end": "2026-06-01"}).status_code == 400


def test_not_configured(client, admin_h):
    assert client.post("/api/analysis", headers=admin_h, json={"start": START, "end": END}).status_code == 503


def test_names_pseudonymized_and_restored(client, admin_h, llm, data, masked):
    """人名（含任务内容里写到的）不发给模型；报告里的代号换回真名，塞语 / 英语里中文名带拼音。"""
    teams = {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}
    ws = client.post("/api/workers/bulk", headers=admin_h, json={"names": ["张伟", "欧阳娜娜"], "team_id": teams["T3"]}).json()
    h3 = login(client, "t3_leader1", "t3_leader1")
    client.post("/api/tasks", headers=h3, json={
        "client_id": str(uuid.uuid4()), "lang": "zh", "recorded_at": _at(10),
        "content": "张伟和欧阳娜娜、An Busy 一起更换 3 号泵", "worker_ids": [ws[0]["id"], ws[1]["id"]]})

    def answer(body):  # 模型「写」的报告：只会用到它看到的代号
        sent = json.loads(body["messages"][1]["content"].split("\n", 1)[1])
        codes = [p["name"] for p in sent["people"]]
        return json.dumps({
            "summary": " ".join(codes) + " PERSON_99",
            "attention": [
                {"kind": "person", "who": p["name"], "reason": f"{p['name']} has {p['tasks']} tasks"}
                for p in sent["people"]
            ][:8] + [{"kind": "person", "who": "PERSON_99", "reason": "2 tasks"}],
            "points": [{"level": "good", "text": codes[0]}],
            "recommendations": [{"priority": "high", "text": codes[0]}],
            "limitations": [codes[0]],
        })

    llm.reply = answer
    r = client.post("/api/analysis", headers=admin_h,
                    json={"start": START, "end": END, "team_id": data["team"], "lang": "en"}).json()
    rep = client.get(f"/api/analysis/{r['id']}", headers=admin_h).json()
    raw = json.dumps(llm.bodies[-1], ensure_ascii=False)
    for name in ("张伟", "欧阳娜娜", "An Busy", "An Idle"):
        assert name not in raw
    sent = json.loads(llm.bodies[-1]["messages"][1]["content"].split("\n", 1)[1])
    samples = " ".join(x for p in sent["people"] for x in p["sample_tasks"])
    assert "更换 3 号泵" in samples and "PERSON_" in samples  # 任务内容保留，只换了人名
    md = rep["report_md"]
    assert "张伟 (Zhang Wei)" in md and "欧阳娜娜 (Ouyang Nana)" in md and "An Busy" in md
    assert "PERSON_99" in md  # 对照表里没有的代号不乱换
    with SessionLocal() as db:
        structured = db.get(AiReport, rep["id"]).report_json
    attention = {item["who"]: item["reason"] for item in structured["attention"]}
    assert "张伟 (Zhang Wei) has 1 tasks" in attention.values()
    assert "PERSON_99" not in attention
    for key in ("points", "recommendations"):
        assert "PERSON_" not in structured[key][0]["text"]
    assert "PERSON_" not in structured["limitations"][0]
    assert "张伟" in {p["name"] for p in rep["stats"]["people"]}  # 本地统计是真名


def test_real_names_by_default(client, admin_h, llm, data, monkeypatch):
    """内网模型、默认不隐去：真名发给模型；英语报告里中文名本地加拼音，模型自己写了拼音的不重复加。"""
    monkeypatch.setattr("app.outbound.is_local", lambda url: True)
    teams = {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}
    ws = client.post("/api/workers/bulk", headers=admin_h, json={"names": ["李强"], "team_id": teams["T3"]}).json()
    h3 = login(client, "t3_leader1", "t3_leader1")
    client.post("/api/tasks", headers=h3, json={
        "client_id": str(uuid.uuid4()), "lang": "zh", "recorded_at": _at(10),
        "content": "李强更换 5 号泵", "worker_ids": [ws[0]["id"]]})
    llm.reply = lambda body: json.dumps({
        "summary": "李强 did one task; 李强 (Li Qiang) again", "points": [{"level": "good", "text": "An Busy"}],
        "attention": [{"kind": "person", "who": "李强", "reason": "1 task"},
                      {"kind": "person", "who": "Nobody", "reason": "made up"}],
    })
    r = client.post("/api/analysis", headers=admin_h,
                    json={"start": START, "end": END, "team_id": data["team"], "lang": "en"}).json()
    body = llm.bodies[-1]
    raw = json.dumps(body, ensure_ascii=False)
    assert "李强" in raw and "An Busy" in raw and "PERSON_" not in body["messages"][1]["content"]
    assert "real names" in body["messages"][0]["content"]
    with SessionLocal() as db:
        rj = db.get(AiReport, r["id"]).report_json
    assert rj["summary"] == "李强 (Li Qiang) did one task; 李强 (Li Qiang) again"
    assert [a["who"] for a in rj["attention"]] == ["李强 (Li Qiang)"]  # 编出来的人不要


def test_external_model_never_gets_names(client, admin_h, llm, data):
    """外部服务：就算没勾「隐去姓名」，发出去的也只有代号，回来换回真名。"""
    teams = {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}
    ws = client.post("/api/workers/bulk", headers=admin_h, json={"names": ["李强"], "team_id": teams["T3"]}).json()
    client.post("/api/tasks", headers=login(client, "t3_leader1", "t3_leader1"), json={
        "client_id": str(uuid.uuid4()), "lang": "zh", "recorded_at": _at(10),
        "content": "李强更换 5 号泵", "worker_ids": [ws[0]["id"]]})

    def reply(body):
        code = re.search(r"NAME_X\d+", body["messages"][1]["content"]).group(0)
        return json.dumps({"summary": f"{code} did one task", "points": [], "attention": []})

    llm.reply = reply
    r = client.post("/api/analysis", headers=admin_h,
                    json={"start": START, "end": END, "team_id": data["team"], "lang": "zh"}).json()
    assert "李强" not in json.dumps(llm.bodies[-1], ensure_ascii=False)
    with SessionLocal() as db:
        assert "NAME_X" not in db.get(AiReport, r["id"]).report_json["summary"]


def test_pinyin_and_display():
    from app.pseudonym import Pseudonyms, display_name, pinyin_name

    assert pinyin_name("张伟") == "Zhang Wei" and pinyin_name("欧阳娜娜") == "Ouyang Nana"
    assert pinyin_name("Petar Petrović") == "Petar Petrović"
    assert display_name("张伟", "zh") == "张伟" and display_name("张伟", "sr") == "张伟 (Zhang Wei)"
    ps = Pseudonyms(["张伟", "张伟明", "Ana", "王"])
    # 长名字先换；拉丁名按整词（Banana 里的 ana 不算）；单字名不在文字里找
    assert ps.text("张伟明和张伟检查 Banana，Ana 记录，王师傅") == "PERSON_01和PERSON_02检查 Banana，PERSON_03 记录，王师傅"
    assert ps.restore("PERSON_02 / PERSON_01", "zh") == "张伟 / 张伟明"


def test_invalid_json_retried(client, admin_h, llm, data):
    llm.reply = lambda body: "bad JSON" if len(llm.bodies) == 1 else "{}"
    r = client.post("/api/analysis", headers=admin_h, json={
        "start": START, "end": END, "team_id": data["team"],
    }).json()
    rep = client.get(f"/api/analysis/{r['id']}", headers=admin_h).json()
    assert rep["status"] == "failed"
    assert rep["error"] == "failed after 2 tries: invalid JSON report or missing summary"
    assert len(llm.bodies) == 2
    assert client.get(f"/api/analysis/{r['id']}/html", headers=admin_h).status_code == 409


def test_html_export(client, admin_h, leader_h, llm, data):
    report = client.post("/api/analysis", headers=admin_h, json={
        "start": START, "end": END, "team_id": data["team"], "lang": "en",
    }).json()
    rid = report["id"]
    path = f"/api/analysis/{rid}/html"
    assert client.get(path, headers=leader_h).status_code == 403
    assert client.get(path, headers=leader_h, params={"download": 1}).status_code == 403
    audit_count = select(func.count()).select_from(AuditLog).where(
        AuditLog.action == "export", AuditLog.entity == "ai_report", AuditLog.entity_id == str(rid),
    )
    view = client.get(path, headers=admin_h)
    assert view.status_code == 200
    assert view.headers["Content-Type"] == "text/html; charset=utf-8"
    assert view.headers["Content-Security-Policy"] == "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
    assert "Content-Disposition" not in view.headers
    subset = client.get(path, headers=admin_h, params={"sections": "team_table, unknown, kpi"})
    assert subset.status_code == 200
    assert subset.text.count("<section data-section=") == 2
    assert subset.text.index('data-section="team_table"') < subset.text.index('data-section="kpi"')
    assert 'data-section="ai_points"' not in subset.text
    assert "<section data-section=" not in client.get(path, headers=admin_h, params={"sections": ""}).text
    with SessionLocal() as db:
        assert db.scalar(audit_count) == 0
    exported = client.get(path, headers=admin_h, params={"download": 1})
    assert exported.status_code == 200 and exported.content == view.content
    assert exported.headers["Content-Disposition"] == f'attachment; filename="ai-report-{START}-{END}.html"'
    with SessionLocal() as db:
        assert db.scalar(audit_count) == 1
        old = db.get(AiReport, rid)
        old.report_json = None
        old.report_md = "## Legacy report"
        db.commit()
    assert client.get(path, headers=admin_h).status_code == 409
    legacy = client.get(f"/api/analysis/{rid}", headers=admin_h).json()
    assert not legacy["has_html"] and legacy["report_md"] == "## Legacy report"
