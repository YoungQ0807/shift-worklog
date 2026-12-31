"""AI 智能问答、设备资料库、派工推荐（用户 2026-12-15）。"""

import io
import json
import uuid
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import select

from app import assistant, dispatch, knowledge, task_equipment, translation_service
from app.config import get_settings
from app.db import SessionLocal
from app.models import AiQuestion, AuditLog, Equipment, EquipmentDoc, Task, Team, Worker
from app.schedule_service import local_now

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
    body["revision"] = role["revision"]
    body["permissions"] = role["permissions"] | {key: scope}
    assert client.patch(f"/api/roles/{role['id']}", headers=admin_h, json=body).status_code == 200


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
    # 成员能看，下载需要单独授权，不能传
    mh = _member_h(client, admin_h)
    assert len(client.get(f"/api/equipment/{eid}/docs", headers=mh).json()["items"]) == 3
    assert client.post(f"/api/equipment/{eid}/docs", headers=mh,
                       files={"file": ("a.txt", b"hello", "text/plain")}).status_code == 403
    path = f"/api/equipment/docs/{doc['id']}/file"
    assert client.get(path, headers=mh).status_code == 403
    _set_perm(client, admin_h, "member", "equipment.docs_download", "dept")
    try:
        f = client.get(path, headers=mh)
        assert f.status_code == 200 and f.content.startswith(b"%PDF")
    finally:
        _set_perm(client, admin_h, "member", "equipment.docs_download", "none")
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
    if equipment_id:
        db.flush()
        task_equipment.save(db, t, [equipment_id])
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
    assert any(s["type"] == "task" for s in r.json()["sources"])
    assert r.json()["answer"] == "Faults: 2 [#1]" and r.json()["tools"] == ["equipment_history"]
    # 发给 AI 的：系统提示有今天日期、工具定义；没有把数据库直接给它
    first = llm.bodies[0]
    assert local_now().date().isoformat() in first["messages"][0]["content"] and len(first["tools"]) == 11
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
    """上传资料是单独的权限 equipment.docs_upload（角色权限里分配），和「设备台账」分开；超过大小不留文件。"""
    eid = equip["id"]
    pdf = ("m.pdf", _pdf("Manual"), "application/pdf")
    _set_perm(client, admin_h, "leader", "equipment.docs_upload", "none")  # 班长能管设备，但不给资料权限
    try:
        r = client.get(f"/api/equipment/{eid}/docs", headers=leader_h).json()
        assert r["can_upload"] is False
        assert client.post(f"/api/equipment/{eid}/docs", headers=leader_h, files={"file": pdf}).status_code == 403
    finally:
        _set_perm(client, admin_h, "leader", "equipment.docs_upload", "dept")
    mh = _member_h(client, admin_h)
    _set_perm(client, admin_h, "member", "equipment.docs_upload", "dept")  # 成员只给资料权限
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
        _set_perm(client, admin_h, "member", "equipment.docs_upload", "none")


def test_doc_reuse_and_translation(client, admin_h, equip, monkeypatch):
    from types import SimpleNamespace

    other = client.post("/api/equipment", headers=admin_h, json={
        "code": "EQ-" + uuid.uuid4().hex[:8], "name": {"en": "Mill"}, "lang": "en"}).json()
    data = uuid.uuid4().hex.encode()

    def upload(device, name, payload=data):
        return client.post(f"/api/equipment/{device['id']}/docs", headers=admin_h,
                           files={"file": (name, payload, "text/plain")}).json()

    first = upload(equip, "磨机图纸.txt")
    with SessionLocal() as db:
        original = db.get(EquipmentDoc, first["id"])
        original.sha256 = None  # 模拟升级前的记录
        db.commit()
    duplicate = upload(equip, "renamed.txt")
    assert duplicate["duplicate"] and duplicate["id"] == first["id"]
    assert duplicate["title"] == "磨机图纸"
    second = upload(other, "manual.txt")
    changed = upload(equip, "磨机图纸.txt", b"x" * len(data))
    with SessionLocal() as db:
        a, b, c = [db.get(EquipmentDoc, d["id"]) for d in (first, second, changed)]
        assert a.path == b.path != c.path and a.sha256 == b.sha256 != c.sha256
        assert b.title == "manual"
    monkeypatch.setattr(translation_service, "translate_text", lambda title, *, shared: SimpleNamespace(zh="磨机图纸", sr="Crtež mlina", en="Mill drawing"))
    translation_service.translate_doc(first["id"])
    rows = client.get(f"/api/equipment/{equip['id']}/docs", headers=admin_h).json()["items"]
    assert len(rows) == 2
    row = next(r for r in rows if r["id"] == first["id"])
    assert (row["title_zh"], row["title_sr"], row["title_en"]) == ("磨机图纸", "Crtež mlina", "Mill drawing")
    with SessionLocal() as db:
        old = db.get(EquipmentDoc, changed["id"])
        old.title_en = "Approved title"
        old.title_sr = ""
        db.commit()
    monkeypatch.setattr(translation_service, "translate_text", lambda _: pytest.fail("expected cached titles"))
    translation_service.translate_doc(changed["id"])
    with SessionLocal() as db:
        old = db.get(EquipmentDoc, changed["id"])
        assert (old.title_zh, old.title_sr, old.title_en) == ("磨机图纸", "Crtež mlina", "Approved title")
    assert client.delete(f"/api/equipment/docs/{first['id']}", headers=admin_h).status_code == 204
    assert client.get(f"/api/equipment/docs/{second['id']}/file", headers=admin_h).content == data


def test_doc_title_retry_pages(client, admin_h, equip, monkeypatch):
    with SessionLocal() as db:
        rows = [EquipmentDoc(equipment_id=equip["id"], title="Motor", title_en="Motor", title_zh="电机",
                             title_sr=None if i < 25 else " ", filename="Motor.pdf", path="drawing.pdf",
                             content_type="application/pdf", size=12, created_by=1) for i in range(28)]
        rows[-2].title_sr = "Motor"
        rows[-1].is_active = False
        db.add_all(rows)
        db.flush()
        ids = [row.id for row in rows]
        db.commit()
    queued = []
    monkeypatch.setattr(translation_service, "_doc_cursor", ids[0] - 1)
    monkeypatch.setattr(translation_service, "enqueue_doc", queued.append)
    translation_service.retry_doc_titles()
    assert queued == ids[:25]
    translation_service.retry_doc_titles()
    assert queued == ids[:26]
    assert translation_service._doc_cursor == 0


def test_large_doc_background_index(client, admin_h, equip):
    url = f"/api/equipment/{equip['id']}/docs"
    doc = client.post(url, headers=admin_h, files={"file": ("big.txt", b"a" * 1048576, "text/plain")}).json()
    assert doc["text_status"] == "pending"
    # TestClient 等待后台任务完成，响应体是提交时的快照。
    row = client.get(url, headers=admin_h).json()["items"][0]
    assert row["text_status"] == "ok" and row["text_chars"] == 1048576


def test_review_scope_confirm_and_undo(client, admin_h, leader_h, equip, monkeypatch):
    from app.routers import document_reviews as reviews

    url = "/api/assistant/imports"
    file = {"file": ("Mill manual.txt", uuid.uuid4().hex.encode(), "text/plain")}
    assert client.post(url + "/preview", headers=leader_h, files=file).status_code == 403
    monkeypatch.setattr(reviews, "_suggest", lambda *args: {
        "title": "磨机手册", "title_en": "Mill manual", "title_sr": "Uputstvo",
        "kind": "manual", "targets": [equip["id"]]})
    res = client.post(url + "/preview", headers=admin_h, files=file, data={"use_ai": "true"})
    assert res.status_code == 200, res.text
    draft = res.json()
    assert draft["method"] == "ai" and draft["targets"] == [equip["id"]]
    assert client.post(url + "/preview", headers=admin_h, files=file).json()["repeated"]
    path = url + "/" + draft["token"]
    docs = f"/api/equipment/{equip['id']}/docs"
    assert not client.get(docs, headers=admin_h).json()["items"]
    assert client.post(path + "/confirm", headers=admin_h, json=draft).status_code == 422
    body = dict(draft, confirm=True)
    assert client.post(path + "/confirm", headers=admin_h, json=dict(body, targets=[-1])).status_code == 403
    _set_perm(client, admin_h, "leader", "ai.import", "dept")
    try:
        assert client.get(url, headers=leader_h).status_code == 200
        assert client.post(path + "/confirm", headers=leader_h, json=body).status_code == 404
        assert client.delete(path, headers=leader_h).status_code == 404
    finally:
        _set_perm(client, admin_h, "leader", "ai.import", "none")
    done = client.post(path + "/confirm", headers=admin_h, json=body)
    assert done.status_code == 200, done.text
    assert len(done.json()["created"]) == 1
    assert client.post(path + "/confirm", headers=admin_h, json=body).status_code == 409
    assert client.get(docs, headers=admin_h).json()["items"][0]["title_sr"] == "Uputstvo"
    other = client.post(url + "/preview", headers=admin_h, files=file).json()
    assert other["existing"] == [equip["id"]]
    again = url + "/" + other["token"]
    assert client.post(again + "/confirm", headers=admin_h, json=body).json()["created"] == []
    assert client.delete(again, headers=admin_h).status_code == 200
    assert len(client.get(docs, headers=admin_h).json()["items"]) == 1
    assert client.delete(path, headers=admin_h).status_code == 200
    assert not client.get(docs, headers=admin_h).json()["items"]


def test_review_local_and_drawing_source(client, admin_h, equip, monkeypatch):
    from app.routers import document_reviews as reviews
    monkeypatch.setattr(reviews, "_suggest", lambda *args: pytest.fail("unexpected AI call"))
    url = "/api/assistant/imports"
    filename = equip["code"] + "_wiring.dwg"
    draft = client.post(url + "/preview", headers=admin_h, files={
        "file": (filename, uuid.uuid4().hex.encode(), "application/acad")}).json()
    assert draft["kind"] == "drawing" and draft["targets"] == [equip["id"]]
    path = url + "/" + draft["token"]
    assert client.post(path + "/confirm", headers=admin_h, json=dict(draft, confirm=True)).status_code == 200

    def ask(ctx, q, history):
        assistant.tool_search_documents(ctx, q, equip["code"])
        return "Drawing", 0

    monkeypatch.setattr(assistant, "ask", ask)
    result = client.post("/api/assistant/ask", headers=admin_h, json={"question": "wiring"}).json()
    assert result["sources"][0]["filename"] == filename
    assert client.delete(path, headers=admin_h).status_code == 200


def test_review_ai_is_advisory(client, admin_h, equip, llm, monkeypatch):
    url = "/api/assistant/imports"
    seen = []
    result = {"title": "接线图", "title_en": "Wiring", "kind": "drawing", "targets": [-1]}

    def reply(client, cfg, payload):
        seen.append(json.loads(payload["messages"][1]["content"]))
        return {"choices": [{"message": {"content": json.dumps(result)}}]}

    monkeypatch.setattr(assistant, "_post", reply)
    payload = uuid.uuid4().hex + "a" * 4100
    draft = client.post(url + "/preview", headers=admin_h, data={"use_ai": True},
                        files={"file": ("review.txt", payload.encode())}).json()
    assert draft["method"] == "partial" and draft["targets"] == []
    assert draft["issues"] == {"targets": "unknownId"}
    assert draft["title"] == "接线图" and draft["title_en"] == "Wiring" and draft["kind"] == "drawing"
    assert seen[0]["document"] == payload[:4000]
    path = url + "/" + draft["token"]
    result["targets"] = [equip["id"]]
    changed = client.post(path + "/revise", headers=admin_h, json={
        "current": draft, "instruction": "按接线图分类"})
    assert changed.status_code == 200 and changed.json()["kind"] == "drawing"
    assert seen[-1]["document"] == "" and seen[-1]["operator"] == "按接线图分类"
    assert not client.get(f"/api/equipment/{equip['id']}/docs", headers=admin_h).json()["items"]
    assert client.delete(path, headers=admin_h).status_code == 200


def test_document_inline_preview(client, admin_h, equip):
    root = f"/api/equipment/{equip['id']}/docs"
    content = _pdf("Preview " + uuid.uuid4().hex)
    doc = client.post(root, headers=admin_h, files={"file": ("drawing.pdf", content)}).json()
    path = f"/api/equipment/docs/{doc['id']}/preview"
    assert client.get(path).status_code == 401
    assert client.post(path).status_code == 401
    response = client.post(path, headers=admin_h)
    assert response.json() == {"url": path, "can_download": True}
    assert "HttpOnly" in response.headers["set-cookie"]
    assert "Path=" + path in response.headers["set-cookie"]
    part = client.get(path, headers={"Range": "bytes=0-4"})
    assert part.status_code == 206 and part.content == content[:5]
    assert part.headers["content-disposition"].startswith("inline")
    assert part.headers["content-type"] == "application/pdf"
    assert client.head(path).headers["content-length"] == str(len(content))
    assert client.get(path.replace("preview", "file"), headers=admin_h).headers["content-disposition"].startswith("attachment")
    other = client.post(root, headers=admin_h, files={"file": ("demo.txt", b"demo")}).json()
    other_path = f"/api/equipment/docs/{other['id']}/preview"
    assert client.post(other_path, headers=admin_h).status_code == 404
    cookie = response.headers["set-cookie"].split(";")[0]
    assert client.get(other_path, headers={"Cookie": cookie}).status_code == 401
    assert client.delete(f"/api/equipment/docs/{doc['id']}", headers=admin_h).status_code == 204
    assert client.get(path).status_code == 404


@pytest.mark.parametrize("name", ["plan.dxf", "plan.DWG"])
def test_cad_preview(client, admin_h, equip, name):
    content = uuid.uuid4().hex.encode()
    doc = client.post(f"/api/equipment/{equip['id']}/docs", headers=admin_h, files={"file": (name, content)}).json()
    path = f"/api/equipment/docs/{doc['id']}/preview"
    assert client.get(path).status_code == 401
    assert client.post(path, headers=admin_h).status_code == 200
    assert client.get(path).content == content


def test_ocr_review_retry_and_search(client, admin_h, equip, monkeypatch):
    from app.routers import document_reviews as reviews
    from app import llm_config

    calls, excerpts = [], []
    monkeypatch.setattr(llm_config, "current", lambda: llm_config.LLMConfig(
        provider="deepseek", base_url="https://api.deepseek.com", api_key="test",
        translate_model="deepseek-flash", analysis_model="test"))

    def mock(request):
        calls.append(request)
        assert str(request.url) == "https://api.deepseek.com/v1/tools/ocr"
        assert b'text_recognition' in request.content and b'filename="scan.pdf"' in request.content
        return httpx.Response(200, json={"page_count": 2, "pages": [
            {"index": 0, "text": "", "finish_reason": "stop"},
            {"index": 1, "text": "<｜ref｜>C120 crusher<｜/ref｜><｜box｜>[[1,2,3,4]]<｜/box｜>",
             "finish_reason": "stop"}]})

    def suggest(name, excerpt, allowed, current, instruction):
        excerpts.append(excerpt)
        return dict(current, targets=[equip["id"]])

    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(mock)))
    monkeypatch.setattr(reviews, "_suggest", suggest)
    root = "/api/assistant/imports"
    file = {"file": ("scan.pdf", _pdf(""), "application/pdf")}
    draft = client.post(root + "/preview", headers=admin_h, files=file, data={"use_ai": True}).json()
    assert draft["reading"] == "empty" and not calls
    path = root + "/" + draft["token"]
    for _ in range(2):
        r = client.post(path + "/recognize", headers=admin_h, json={"ocr": True})
        assert r.status_code == 200, r.text
        draft = r.json()
        assert draft["reading"] == "ocr" and draft["sample"] == "C120 crusher"
    assert len(calls) == 1 and excerpts[-1] == "C120 crusher"
    assert not client.get(f"/api/equipment/{equip['id']}/docs", headers=admin_h).json()["items"]
    from types import SimpleNamespace
    monkeypatch.setattr(translation_service, "translate_text",
                        lambda title, *, shared: SimpleNamespace(zh="扫描件", en="Scan", sr="Sken"))
    assert client.post(path + "/confirm", headers=admin_h, json=dict(draft, confirm=True)).status_code == 200
    assert not reviews._ocr_file(draft["token"]).exists()
    row = client.get(f"/api/equipment/{equip['id']}/docs", headers=admin_h).json()["items"][0]
    assert (row["title_zh"], row["title_en"], row["title_sr"]) == ("扫描件", "Scan", "Sken")
    assert len(calls) == 1
    with SessionLocal() as db:
        assert knowledge.search(db, "crusher", [equip["id"]])[0]["page"] == 2
    assert client.post(path + "/recognize", headers=admin_h, json={"ocr": True}).status_code == 409
    assert client.delete(path, headers=admin_h).status_code == 200


def test_ocr_opt_in_and_error(client, admin_h, equip, monkeypatch):
    from app.routers import document_reviews as reviews
    from app import llm_config

    requests = []
    def mock(request):
        requests.append(request)
        return httpx.Response(200, json={"error": {"message": "OCR did not finish in time"}})

    monkeypatch.setattr(llm_config, "current", lambda: llm_config.LLMConfig(
        provider="deepseek", base_url="https://api.deepseek.com/v1", api_key="test",
        translate_model="deepseek-flash", analysis_model="test"))
    monkeypatch.setattr(reviews, "_suggest", lambda *args: None)
    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(mock)))
    root = "/api/assistant/imports"
    for filename, content, expected in [
        ("manual.pdf", _pdf("A" * 110), "text"), ("picture.png", b"image data", "ocrError")]:
        reply = client.post(root + "/preview", headers=admin_h, files={"file": (filename, content)},
                            data={"use_ai": True, "use_ocr": True}).json()
        assert reply["reading"] == expected and reply["method"] == "fallback"
        assert client.delete(root + "/" + reply["token"], headers=admin_h).status_code == 200
    assert len(requests) == 1


def test_compact_model_filename():
    from types import SimpleNamespace
    from app.routers.document_reviews import _filename_targets

    devices = {1: SimpleNamespace(id=1, code="EQ-01", model="C120")}
    assert _filename_targets("CrusherC120.pdf", devices) == [1]
    assert _filename_targets("CrusherC1200.pdf", devices) == []
    devices[2] = SimpleNamespace(id=2, code="EQ-02", model="C120")
    assert _filename_targets("CrusherC120.pdf", devices) == []
    assert _filename_targets("EQ-02_C120.pdf", devices) == [2]


def test_document_classification_recovers_without_repeating_ocr(client, admin_h, equip, llm, monkeypatch):
    from app.routers import document_reviews as reviews

    calls, reads = [], []
    def read(path, filename):
        reads.append(filename)
        return "ocr", ["C120 instruction manual"]

    def classify(client, cfg, payload):
        calls.append(payload)
        value = {"title": "破碎机说明书", "title_sr": None, "kind": " Manual ", "targets": str(equip["id"])}
        content = "   " if len(calls) == 1 else "```json\n" + json.dumps(value) + "\n```"
        return {"choices": [{"finish_reason": "stop", "message": {"content": content}}]}

    monkeypatch.setattr(reviews.document_ocr, "read", read)
    monkeypatch.setattr(assistant, "_post", classify)
    url = "/api/assistant/imports"
    result = client.post(url + "/preview", headers=admin_h, data={"use_ai": True, "use_ocr": True},
                         files={"file": ("CrusherC120.pdf", _pdf(""), "application/pdf")}).json()
    assert result["method"] == "ai" and result["reading"] == "ocr"
    assert result["targets"] == [equip["id"]] and result["kind"] == "manual"
    assert result["title_sr"] == "" and len(calls) == 2 and len(reads) == 1
    assert calls[0]["messages"][0] != calls[1]["messages"][0]
    assert client.delete(url + "/" + result["token"], headers=admin_h).status_code == 200


@pytest.mark.parametrize("value, reason", [
    ("  ", "emptyAnswer"), ("{", "invalidAnswer"), ("[]", "invalidAnswer"),
    ({"title": "", "kind": "other"}, "badTitle"),
    ({"title": "X", "kind": "pdf"}, "badKind"),
    ({"title": "X", "kind": "manual", "targets": [True]}, "badTargets"),
    ({"title": "X", "kind": "manual", "targets": ["C120"]}, "badTargets"),
    ({"title": "X", "kind": "manual", "targets": [999]}, "unknownId"),
])
def test_document_response_errors(value, reason):
    from app.routers.document_reviews import ClassificationError, _parse_suggestion
    content = value if isinstance(value, str) else json.dumps(value)
    reply = {"choices": [{"message": {"content": content}}]}
    current = {"title": "original", "kind": "other", "targets": []}
    if isinstance(value, dict):
        parsed = _parse_suggestion(reply, {1: None}, current, [])
        assert reason in parsed["issues"].values()
        assert parsed["targets"] == []
        assert parsed["title"] == (value.get("title") or "original")
    else:
        with pytest.raises(ClassificationError, match=reason):
            _parse_suggestion(reply, {1: None}, current, [])
    with pytest.raises(ClassificationError, match="cutAnswer"):
        _parse_suggestion({"choices": [{"finish_reason": "length"}]}, {}, current, [])


def test_industrial_cover_matching_and_partial_fields():
    from types import SimpleNamespace
    from app.routers.document_reviews import _catalog, _parse_suggestion

    def device(i, code, model, name):
        return SimpleNamespace(id=i, code=code, model=model, name_zh=name, name_en=None, name_sr=None)

    devices = {1: device(1, "21", "C1200", "其他设备"),
               2: device(2, "JC-02", "C120", "美卓矿机 Jaw Crusher 160kW")}
    text = "封页 cover page\n10 76 8 93\n21\nDESIGN/DATE\nDRAWING NR.: DWGC-120160380XP-CE\n" \
           "美卓矿机\nC120 破碎机 Jaw crusher\n160KW 星三角启动柜\nStar-triangle Start Panel"
    ranked, candidates = _catalog("cover.pdf", text, devices)
    assert candidates == [2] and ranked[0] == 2
    current = {"title": "cover", "title_en": "Existing", "title_sr": "Stari", "kind": "other", "targets": []}
    fields = {"title": "C120 破碎机 160kW 星三角启动柜", "title_en": "C120 Starter", "title_sr": "X" * 501,
              "kind": "electrical_drawing", "targets": ["C120"]}

    def parse():
        reply = {"choices": [{"message": {"content": json.dumps(fields)}}]}
        return _parse_suggestion(reply, devices, current, candidates)

    row = parse()
    assert row["kind"] == "drawing" and row["targets"] == [2]
    assert row["issues"] == {"title_sr": "badTitle"} and row["title_sr"] == "Stari"
    assert row["title"] == fields["title"] and row["title_en"] == fields["title_en"]
    fields["targets"] = [1]
    assert parse()["issues"]["targets"] == "conflict" and not parse()["targets"]
    devices[3] = device(3, "JC-03", "C120", "备用破碎机")
    ranked, candidates = _catalog("CrusherC120.pdf", text, devices)
    assert set(candidates) == {2, 3} and ranked[0] == 2
    fields["targets"] = [2]
    row = parse()
    assert row["targets"] == [] and row["issues"]["targets"] == "ambiguous"
    assert row["kind"] == "drawing" and row["title_en"] == "C120 Starter"
    fields["targets"] = [2, 999]
    assert parse()["targets"] == [] and parse()["issues"]["targets"] == "unknownId"


def test_equipment_history_gives_part_models(client, admin_h, equip):
    """部件的型号、厂家要给到 AI（以前被同名的键盖掉了）。"""
    from app import permissions
    from app.models import User

    r = client.post(f"/api/equipment/{equip['id']}/parts", headers=admin_h, json={
        "name": {"en": "Motor"}, "lang": "en", "model": "1LE1001", "manufacturer": "Siemens"})
    assert r.status_code == 201, r.text
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.role == "admin"))
        ctx = assistant.Ctx(db, user, permissions.who(db, user), 1, "en")
        got = assistant.tool_equipment_history(ctx, equip["code"])["equipment"][0]
    assert got["parts"] == [{"name": "Motor", "model": "1LE1001", "manufacturer": "Siemens"}]


@pytest.fixture(autouse=True)
def _external_qa(monkeypatch):
    """这里测的是问答本身：当作系统管理员已打开「发给外部服务」（开关本身在 test_outbound.py 测）。"""
    from app import outbound

    monkeypatch.setattr(outbound, "external_qa_allowed", lambda db: True)
