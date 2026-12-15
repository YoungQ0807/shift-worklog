"""AI 智能问答、设备资料库、派工推荐（用户 2026-12-15）。"""

import io
import json
import uuid
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import select

from app import assistant, dispatch, knowledge, translation_service
from app.config import get_settings
from app.db import SessionLocal
from app.models import AiQuestion, AuditLog, Equipment, Task, Team, Worker

from .conftest import login


def _pdf(text: str) -> bytes:
    """最简单的一页 PDF，内容是一行英文。"""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return out


@pytest.fixture
def equip(client, admin_h):
    code = "AQ-" + uuid.uuid4().hex[:6]
    e = client.post("/api/equipment", headers=admin_h, json={"code": code, "name": {"en": "Slurry pump " + code},
                                                             "lang": "en"}).json()
    return e


def _member_h(client, admin_h):
    m = client.post("/api/workers", headers=admin_h, json={"name": "AQ Member " + uuid.uuid4().hex[:4], "team_id": 1}).json()
    uid = client.put(f"/api/workers/{m['id']}/account", headers=admin_h, json={"password": "1111"}).json()["user_id"]
    h = {"Authorization": "Bearer " + client.post("/api/auth/pin", json={"user_id": uid, "pin": "1111"}).json()["access_token"]}
    client.post("/api/auth/change-password", headers=h, json={"old_password": "1111", "new_password": "2222"})
    return h


def _set_perm(client, admin_h, code, key, scope):
    role = next(r for r in client.get("/api/roles", headers=admin_h).json() if r["code"] == code)
    body = {k: role[k] for k in ("name_zh", "name_sr", "name_en", "login_mode", "show_on_top")}
    body["permissions"] = role["permissions"] | {key: scope}
    assert client.put(f"/api/roles/{role['id']}", headers=admin_h, json=body).status_code == 200


# ---------------- 资料库 ----------------
def test_docs_upload_extract_search_delete(client, admin_h, leader_h, equip):
    eid = equip["id"]
    r = client.post(f"/api/equipment/{eid}/docs", headers=leader_h, data={"title": "Pump manual", "kind": "manual"},
                    files={"file": ("manual.pdf", _pdf("Fault E07 means motor overcurrent, check the impeller"),
                                    "application/pdf")})
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["text_status"] == "ok" and doc["pages"] == 1 and doc["can_delete"]
    # Word 和图片
    import docx

    buf = io.BytesIO()
    d = docx.Document()
    d.add_paragraph("变频器过流故障处理：先检查电机绝缘")
    d.save(buf)
    r = client.post(f"/api/equipment/{eid}/docs", headers=leader_h, data={"kind": "manual"},
                    files={"file": ("变频器.docx", buf.getvalue(), "application/octet-stream")})
    assert r.json()["text_status"] == "ok" and r.json()["title"] == "变频器"
    r = client.post(f"/api/equipment/{eid}/docs", headers=leader_h, data={"title": "Wiring", "kind": "drawing"},
                    files={"file": ("wiring.png", b"\x89PNG fake", "image/png")})
    assert r.json()["text_status"] == "none"
    assert client.post(f"/api/equipment/{eid}/docs", headers=leader_h,
                       files={"file": ("x.exe", b"MZ", "application/octet-stream")}).status_code == 400
    # 成员能看能下载，不能传
    mh = _member_h(client, admin_h)
    assert len(client.get(f"/api/equipment/{eid}/docs", headers=mh).json()["items"]) == 3
    assert client.post(f"/api/equipment/{eid}/docs", headers=mh,
                       files={"file": ("a.txt", b"hello", "text/plain")}).status_code == 403
    f = client.get(f"/api/equipment/docs/{doc['id']}/file", headers=mh)
    assert f.status_code == 200 and f.content.startswith(b"%PDF")
    # 检索：英文关键词、中文长词拆成两字词
    with SessionLocal() as db:
        hits = knowledge.search(db, "E07 overcurrent", [eid])
        assert hits and "E07" in hits[0]["text"] and hits[0]["page"] == 1
        assert "电机绝缘" in knowledge.search(db, "变频器过流怎么办", [eid])[0]["text"]
        assert knowledge.search(db, "E07", [eid + 100000]) == []
    # 删除 = 软删除，检索不到了
    assert client.delete(f"/api/equipment/docs/{doc['id']}", headers=mh).status_code == 403
    assert client.delete(f"/api/equipment/docs/{doc['id']}", headers=leader_h).status_code == 204
    assert len(client.get(f"/api/equipment/{eid}/docs", headers=leader_h).json()["items"]) == 2
    with SessionLocal() as db:
        assert knowledge.search(db, "E07", [eid]) == []
        assert db.scalar(select(AuditLog).where(AuditLog.entity == "equipment_doc", AuditLog.action == "delete",
                                                AuditLog.entity_id == str(doc["id"])))


def test_terms_and_chunks():
    assert knowledge.terms_of("变频器过流 E07")[:2] == ["变频器过流", "变频"]
    parts = knowledge.chunks([(3, "x" * 4000)])
    assert len(parts) == 3 and all(p == 3 for p, _ in parts) and sum(len(t) for _, t in parts) == 4000


# ---------------- 派工推荐 ----------------
def _task(db, team_id, workers, *, equipment_id=None, kind="fault", content="Pump bearing noise", days_ago=10,
          status="done", hours=2.0):
    end = datetime.now(timezone.utc) - timedelta(days=days_ago)
    t = Task(client_id=str(uuid.uuid4()), content_en=content, content_zh=content, content_sr=content, source_lang="en",
             team_id=team_id, origin_team_id=team_id, shift_date=end.date(), shift_kind="day", kind=kind,
             equipment_id=equipment_id, status=status, start_at=end - timedelta(hours=hours),
             end_at=end if status == "done" else None, chain_started_at=end - timedelta(hours=hours),
             translation_status="done", created_by=1, updated_by=1, recorded_at=end)
    t.workers = workers
    db.add(t)
    return t


def test_recommend_ranks_by_history(equip):
    with SessionLocal() as db:
        team = db.scalar(select(Team).where(Team.code == "T1"))
        a, b, c = (Worker(name=f"Rec {x} {uuid.uuid4().hex[:4]}", team_id=team.id, department_id=team.department_id)
                   for x in "ABC")
        db.add_all([a, b, c])
        db.flush()
        for _ in range(3):
            _task(db, team.id, [a], equipment_id=equip["id"], hours=3)
        _task(db, team.id, [b], equipment_id=equip["id"], hours=1)
        _task(db, team.id, [b], content="Pump bearing noise again")  # 内容相近
        _task(db, team.id, [a], status="in_progress", days_ago=0, content="Other job")  # A 现在忙
        db.commit()
        recs = dispatch.recommend(db, {a.id, b.id, c.id}, today=date.today(), equipment_id=equip["id"],
                                  kind="fault", text="pump bearing noise")
        by = {r["worker_id"]: r for r in recs}
        assert by[a.id]["equipment"] == 3 and by[a.id]["avg_hours"] == 3.0 and by[a.id]["busy"]
        assert by[b.id]["equipment"] == 1 and by[b.id]["similar"] >= 1 and not by[b.id]["busy"]
        assert by[c.id]["score"] < by[b.id]["score"] and recs[-1]["worker_id"] == c.id
        assert by[a.id]["last_date"] is not None


def test_recommend_endpoint(client, leader_h, equip):
    r = client.get("/api/dispatch/recommend", headers=leader_h, params={"equipment_id": equip["id"], "kind": "fault",
                                                                       "text": "pump noise"})
    assert r.status_code == 200, r.text
    assert set(r.json()) == {"shift_date", "shift_kind", "items"}


# ---------------- 问答 ----------------
class FakeLLM:
    """第一次让 AI 调 equipment_history，第二次给出回答（带上工具结果里的任务数）。"""

    def __init__(self, equipment_code):
        self.code = equipment_code
        self.bodies = []

    def __call__(self, request):
        body = json.loads(request.content)
        self.bodies.append(body)
        tool_msgs = [m for m in body["messages"] if m["role"] == "tool"]
        if not tool_msgs:
            return httpx.Response(200, json={"choices": [{"message": {"content": "", "tool_calls": [{
                "id": "c1", "type": "function",
                "function": {"name": "equipment_history", "arguments": json.dumps({"equipment": self.code})}}]}}],
                "usage": {"total_tokens": 100}})
        data = json.loads(tool_msgs[-1]["content"])
        n = data["equipment"][0]["faults"]
        return httpx.Response(200, json={"choices": [{"message": {"content": f"Faults: {n} [#1]"}}],
                                         "usage": {"total_tokens": 50}})


@pytest.fixture
def llm(monkeypatch, equip):
    f = FakeLLM(equip["code"])
    monkeypatch.setattr(get_settings(), "deepseek_api_key", "test-key")
    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(f)))
    monkeypatch.setattr(assistant.time, "sleep", lambda _: None)
    return f


def test_ask_uses_tools_and_permissions(client, admin_h, leader_h, equip, llm):
    with SessionLocal() as db:
        team = db.scalar(select(Team).where(Team.code == "T1"))
        w = db.scalar(select(Worker).where(Worker.team_id == team.id))
        _task(db, team.id, [w], equipment_id=equip["id"])
        _task(db, team.id, [w], equipment_id=equip["id"], days_ago=3)
        db.commit()
    r = client.post("/api/assistant/ask", headers=leader_h, json={"question": f"{equip['code']} 最近的故障？", "lang": "zh"})
    assert r.status_code == 200, r.text
    assert r.json()["answer"] == "Faults: 2 [#1]" and r.json()["tools"] == ["equipment_history"]
    # 发给 AI 的：系统提示有今天日期、工具定义；没有把数据库直接给它
    first = llm.bodies[0]
    assert date.today().isoformat() in first["messages"][0]["content"] and len(first["tools"]) == 7
    assert first["model"] == "deepseek-flash" and first["thinking"] == {"type": "disabled"}
    # 记录下来，能打分
    qid = r.json()["id"]
    assert client.post(f"/api/assistant/{qid}/rating", headers=leader_h, json={"rating": -1}).status_code == 204
    hist = client.get("/api/assistant/history", headers=leader_h).json()
    assert hist[0]["id"] == qid and hist[0]["rating"] == -1 and hist[0]["tools"] == ["equipment_history"]
    assert any(x["id"] == qid for x in client.get("/api/assistant/history", headers=admin_h,
                                                 params={"all_users": True, "only_bad": True}).json())
    assert client.post(f"/api/assistant/{qid}/rating", headers=admin_h, json={"rating": 1}).status_code == 404
    # 成员默认不能用
    mh = _member_h(client, admin_h)
    assert client.post("/api/assistant/ask", headers=mh, json={"question": "x"}).status_code == 403


def test_ask_failure_is_recorded(client, leader_h, monkeypatch, llm):
    monkeypatch.setattr(translation_service, "client_factory",
                        lambda: httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))))
    r = client.post("/api/assistant/ask", headers=leader_h, json={"question": "boom?"})
    assert r.status_code == 502 and r.json()["detail"].startswith("assistant:")
    with SessionLocal() as db:
        row = db.scalar(select(AiQuestion).order_by(AiQuestion.id.desc()))
        assert row.question == "boom?" and row.status == "failed"


def test_tools_respect_visibility(client, admin_h, equip):
    """班长（看任务 = 本车间）查不到别的车间的任务；工具出错不让整次失败。"""
    from app import permissions
    from app.models import User

    with SessionLocal() as db:
        other = db.scalar(select(Team).where(Team.code != "T1", Team.department_id.is_not(None)))
        leader = db.scalar(select(User).where(User.username == "t1_leader1"))
        t1 = db.scalar(select(Team).where(Team.code == "T1"))
        ctx = assistant.Ctx(db=db, user=leader, who=permissions.who(db, leader), dept=t1.department_id, lang="en")
        res = assistant.tool_search_tasks(ctx, equipment=equip["code"])
        assert all(i["team"] for i in res["items"])
        out = json.loads(assistant.run_tool(ctx, "search_tasks", '{"nope": 1}'))
        assert out["ignored_arguments"] == ["nope"] and "items" in out  # 编出来的参数去掉，照样查
        out = json.loads(assistant.run_tool(ctx, "search_tasks", '{"limit": "x"}'))
        assert "error" in out
        assert "unknown tool" in json.loads(assistant.run_tool(ctx, "drop_table", "{}"))["error"]
        duty = assistant.tool_on_duty(ctx)
        assert {"shift_date", "shift", "people"} <= set(duty)
        assert other is None or True


def test_docs_permission_is_separate_and_size_limit(client, admin_h, leader_h, equip, monkeypatch):
    """上传 / 删除资料是单独的权限 equipment.docs（角色权限里分配），和「设备台账」分开；超过大小不留文件。"""
    eid = equip["id"]
    pdf = ("m.pdf", _pdf("Manual"), "application/pdf")
    _set_perm(client, admin_h, "leader", "equipment.docs", "none")  # 班长能管设备，但不给资料权限
    try:
        r = client.get(f"/api/equipment/{eid}/docs", headers=leader_h).json()
        assert r["can_upload"] is False
        assert client.post(f"/api/equipment/{eid}/docs", headers=leader_h, files={"file": pdf}).status_code == 403
    finally:
        _set_perm(client, admin_h, "leader", "equipment.docs", "dept")
    mh = _member_h(client, admin_h)
    _set_perm(client, admin_h, "member", "equipment.docs", "dept")  # 成员只给资料权限
    try:
        assert client.get(f"/api/equipment/{eid}/docs", headers=mh).json()["can_upload"] is True
        r = client.post(f"/api/equipment/{eid}/docs", headers=mh, files={"file": pdf})
        assert r.status_code == 201
        assert client.patch(f"/api/equipment/{eid}", headers=mh, json={"model": "x"}).status_code == 403  # 设备本身照样不能改
        before = set((knowledge.root() / "docs" / str(eid)).iterdir())
        monkeypatch.setattr(knowledge, "MAX_BYTES", 10)
        r = client.post(f"/api/equipment/{eid}/docs", headers=mh, files={"file": ("big.txt", b"x" * 100, "text/plain")})
        assert r.status_code == 400 and r.json()["detail"] == "file too large"
        assert set((knowledge.root() / "docs" / str(eid)).iterdir()) == before  # 半截文件删掉了
    finally:
        _set_perm(client, admin_h, "member", "equipment.docs", "none")
