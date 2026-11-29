import json
import uuid

import httpx
import pytest

from app import analysis, translation_service
from app.config import get_settings

from .conftest import login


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
        content = self.reply(body) if self.reply else "## 1. Summary\n- ok"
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


@pytest.fixture(scope="module")
def data(client, admin_h):
    """3 班：两个人，其中一人做了 2 条有工时的任务，另一人 0 条；还有一条没人参与的任务。"""
    teams = {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}
    ws = client.post("/api/workers/bulk", headers=admin_h, json={"names": ["An Busy", "An Idle"], "team_id": teams["T3"]}).json()
    h3 = login(client, "t3_leader1", "t3_leader1")
    mk = lambda **kw: client.post("/api/tasks", headers=h3, json={"client_id": str(uuid.uuid4()), "lang": "en",
                                                                 "recorded_at": "2026-11-21T10:00:00+01:00"} | kw).json()
    mk(content="Replace idler", worker_ids=[ws[0]["id"]], status="done",
       start_at="2026-11-21T08:00:00+01:00", end_at="2026-11-21T11:00:00+01:00")
    mk(content="Check pump seal", worker_ids=[ws[0]["id"]], status="done",
       start_at="2026-11-21T11:00:00+01:00", end_at="2026-11-21T12:30:00+01:00")
    mk(content="Clean thickener launder")
    return {"team": teams["T3"], "busy": ws[0]["name"], "idle": ws[1]["name"]}


def test_permissions(client, leader_h):
    assert client.get("/api/analysis", headers=leader_h).status_code == 403
    assert client.post("/api/analysis", headers=leader_h, json={"start": "2026-11-01", "end": "2026-11-30"}).status_code == 403


def test_report_flow(client, admin_h, llm, data):
    r = client.post("/api/analysis", headers=admin_h,
                    json={"start": "2026-11-01", "end": "2026-11-30", "team_id": data["team"], "lang": "sr"})
    assert r.status_code == 201
    rep = client.get(f"/api/analysis/{r.json()['id']}", headers=admin_h).json()
    assert rep["status"] == "done" and rep["report_md"].startswith("## 1.")
    assert rep["usage"] == {"prompt_tokens": 1200, "completion_tokens": 300}
    # 统计由程序算
    people = {p["name"]: p for p in rep["stats"]["people"]}
    busy, idle = people[data["busy"]], people[data["idle"]]
    assert busy["tasks"] == 2 and busy["done"] == 2 and busy["task_hours"] == 4.5
    # 3 班 11 月：3 个完整循环 18 天 + 余下 6 天（位置 0~5，第 5 个是休）5 天
    assert busy["present_shifts"] == busy["scheduled_shifts"] == 23
    assert busy["hours_per_present_shift"] == round(4.5 / 23, 2)
    assert idle["tasks"] == 0 and idle["task_hours"] == 0
    team = rep["stats"]["teams"][0]
    assert team["tasks"] >= 3 and team["tasks_without_workers"] >= 1
    assert data["idle"] in team["members_present_but_no_tasks"]
    # 发给模型的请求：分析模型、不带关闭思考参数、塞语、统计 JSON
    body = llm.bodies[-1]
    assert body["model"] == "deepseek-v4-pro" and "thinking" not in body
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
    r = client.post("/api/analysis", headers=admin_h, json={"start": "2026-11-01", "end": "2026-11-30"}).json()
    rep = client.get(f"/api/analysis/{r['id']}", headers=admin_h).json()
    assert rep["status"] == "failed" and "401" in rep["error"]
    assert len(llm.bodies) == 1  # 4xx 不重试
    llm.status = 200
    assert client.post(f"/api/analysis/{r['id']}/retry", headers=admin_h).status_code == 200
    assert client.get(f"/api/analysis/{r['id']}", headers=admin_h).json()["status"] == "done"
    assert client.post(f"/api/analysis/{r['id']}/retry", headers=admin_h).status_code == 409


def test_server_error_retried_once(client, admin_h, llm, data):
    llm.status = 503
    r = client.post("/api/analysis", headers=admin_h, json={"start": "2026-11-01", "end": "2026-11-30"}).json()
    assert client.get(f"/api/analysis/{r['id']}", headers=admin_h).json()["status"] == "failed"
    assert len(llm.bodies) == 2


def test_empty_period_and_validation(client, admin_h, llm):
    r = client.post("/api/analysis", headers=admin_h, json={"start": "2025-01-01", "end": "2025-01-31"}).json()
    rep = client.get(f"/api/analysis/{r['id']}", headers=admin_h).json()
    assert rep["status"] == "failed" and "no tasks" in rep["error"] and llm.bodies == []
    assert client.post("/api/analysis", headers=admin_h, json={"start": "2026-01-01", "end": "2026-06-01"}).status_code == 400


def test_not_configured(client, admin_h):
    assert client.post("/api/analysis", headers=admin_h, json={"start": "2026-11-01", "end": "2026-11-30"}).status_code == 503


def test_names_pseudonymized_and_restored(client, admin_h, llm, data):
    """人名（含任务内容里写到的）不发给模型；报告里的代号换回真名，塞语 / 英语里中文名带拼音。"""
    teams = {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}
    ws = client.post("/api/workers/bulk", headers=admin_h, json={"names": ["张伟", "欧阳娜娜"], "team_id": teams["T3"]}).json()
    h3 = login(client, "t3_leader1", "t3_leader1")
    client.post("/api/tasks", headers=h3, json={
        "client_id": str(uuid.uuid4()), "lang": "zh", "recorded_at": "2026-11-21T10:00:00+01:00",
        "content": "张伟和欧阳娜娜、An Busy 一起更换 3 号泵", "worker_ids": [ws[0]["id"], ws[1]["id"]]})

    def answer(body):  # 模型「写」的报告：只会用到它看到的代号
        sent = json.loads(body["messages"][1]["content"].split("\n", 1)[1])
        return "## 1. Summary\n- " + " ".join(p["name"] for p in sent["people"]) + " PERSON_99"

    llm.reply = answer
    r = client.post("/api/analysis", headers=admin_h,
                    json={"start": "2026-11-01", "end": "2026-11-30", "team_id": data["team"], "lang": "en"}).json()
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
    assert "张伟" in {p["name"] for p in rep["stats"]["people"]}  # 本地统计是真名


def test_pinyin_and_display():
    from app.pseudonym import Pseudonyms, display_name, pinyin_name

    assert pinyin_name("张伟") == "Zhang Wei" and pinyin_name("欧阳娜娜") == "Ouyang Nana"
    assert pinyin_name("Petar Petrović") == "Petar Petrović"
    assert display_name("张伟", "zh") == "张伟" and display_name("张伟", "sr") == "张伟 (Zhang Wei)"
    ps = Pseudonyms(["张伟", "张伟明", "Ana", "王"])
    # 长名字先换；拉丁名按整词（Banana 里的 ana 不算）；单字名不在文字里找
    assert ps.text("张伟明和张伟检查 Banana，Ana 记录，王师傅") == "PERSON_01和PERSON_02检查 Banana，PERSON_03 记录，王师傅"
    assert ps.restore("PERSON_02 / PERSON_01", "zh") == "张伟 / 张伟明"
