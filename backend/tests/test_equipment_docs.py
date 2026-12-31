"""设备资料抽屉的关键词搜索。"""
import pytest

from app import knowledge
from app.db import SessionLocal
from app.models import EquipmentDoc

from .test_assistant import equip, _member_h
from .test_migrations import engine


def test_search_text_and_names(client, admin_h, equip):
    root = f"/api/equipment/{equip['id']}/docs"
    words = " ".join(f"M{n}" for n in range(12))
    text = "x" * 1498 + "LeŽaj\n变 频\n器 " + "y" * 600 + " 20%_ Đak " + words
    doc = client.post(root, headers=admin_h, files={"file": ("motor.txt", text.encode())}).json()
    image = client.post(root, headers=admin_h, files={"file": ("pump.png", b"image")}).json()
    with SessionLocal() as db:
        d = db.get(EquipmentDoc, image["id"])
        d.title_zh, d.title_en, d.title_sr = "原图", "Drawing", "Šema"
        db.commit()
    member = _member_h(client, admin_h)

    def search(q, **params):
        r = client.get(root + "/search", headers=member, params={"q": q, **params})
        assert r.status_code == 200
        return r.json()

    result = search("lezaj 变频器 20%_ dak")
    item, = result["items"]
    assert not result["truncated"] and not item["name_match"]
    assert item["doc_id"] == doc["id"] and item["total_pages_matched"] == 1
    hit, = item["hits"]
    assert hit["page"] is None and len(hit["snippet"]) <= 200
    assert all(s in hit["snippet"] for s in ("LeŽaj 变频器", "20%_", "Đak"))
    assert search("频")["items"] and not search("20__")["items"] and not search("20%ak")["items"]
    assert not search("motor 变频器")["items"]  # 名称和正文不能凑词
    assert search("原图 drawing sema pump") == {"items": [
        {"doc_id": image["id"], "name_match": True, "total_pages_matched": 0, "hits": []}], "truncated": False, "pending": False}
    assert not search("pump", doc_id=doc["id"])["items"]
    assert search(words)["items"] and not search(words + " missing")["items"]
    assert search("  " + "x" * 100 + "  ")["items"]
    for q in ("  ", "x" * 101):
        assert client.get(root + "/search", headers=member, params={"q": q}).status_code == 422
    assert client.get(root + "/search?q=pump").status_code == 401
    other = client.post("/api/equipment", headers=admin_h, json={
        "code": "other-" + str(equip["id"]), "name": {"en": "Other"}, "lang": "en"}).json()
    path = f"/api/equipment/{other['id']}/docs/search"
    assert not client.get(path, headers=member, params={"q": "pump"}).json()["items"]
    params = {"q": "pump", "doc_id": image["id"]}
    assert client.get(path, headers=member, params=params).status_code == 404
    client.delete(f"/api/equipment/docs/{image['id']}", headers=admin_h)
    assert not search("pump")["items"]
    assert client.get(root + "/search", headers=member, params=params).status_code == 404


def test_search_fold_and_offsets(client, admin_h, equip):
    root = f"/api/equipment/{equip['id']}/docs"
    # 前面的连字展开，后面的组合符号消失。折叠前后总长度相同，命中位置仍然会变。
    text = "ﬃ" * 100 + " Lez\u030caj ＱＦ１ Đak " + "x\u030c" * 200 + " fin"
    client.post(root, headers=admin_h, files={"file": ("ＱＦ１-Ležaj.txt", text.encode())})
    for q in ("lezaj qf1", "LEZ\u030cAJ ＱＦ１"):
        item, = client.get(root + "/search", headers=admin_h, params={"q": q}).json()["items"]
        assert item["name_match"] and "Ležaj ＱＦ１" in item["hits"][0]["snippet"]
    item, = client.get(root + "/search", headers=admin_h, params={"q": "qf1 dak ﬁn"}).json()["items"]
    snippet = item["hits"][0]["snippet"]
    assert "ＱＦ１ Đak" in snippet and "fin" in snippet and len(snippet) <= 200
    assert not client.get(root + "/search", headers=admin_h, params={"q": "\u030c"}).json()["items"]


def test_search_pages_and_limits(client, admin_h, equip):
    root = f"/api/equipment/{equip['id']}/docs"
    doc = client.post(root, headers=admin_h, files={"file": ("table.pdf", b"fake")}).json()
    with SessionLocal() as db:
        row = db.get(EquipmentDoc, doc["id"])
        knowledge._add_chunks(db, row, [(1, "Alpha"), (2, "Beta")] +
                              [(n, "Alpha" if k == 0 else "Beta") for n in range(3, 504) for k in range(2)])
        db.commit()
    for params, limit in [({}, 5), ({"doc_id": doc["id"]}, 500)]:
        result = client.get(root + "/search", headers=admin_h, params={"q": "alpha beta", **params}).json()
        item, = result["items"]
        assert item["total_pages_matched"] == 501 and result["truncated"]
        assert [h["page"] for h in item["hits"]] == list(range(3, 3 + limit))
    with SessionLocal() as db:
        for i in range(51):
            db.add(EquipmentDoc(equipment_id=equip["id"], title=f"Sheet {i}", filename="a.png", path="a",
                                size=1, content_type="image/png", created_by=row.created_by))
        db.commit()
    result = client.get(root + "/search?q=sheet", headers=admin_h).json()
    assert result["truncated"] and len(result["items"]) == 50


def test_search_languages(client, admin_h, equip):
    root = f"/api/equipment/{equip['id']}/docs"
    doc = client.post(root, headers=admin_h, files={"file": ("table.pdf", b"fake")}).json()
    with SessionLocal() as db:
        for lang, pages in [(None, [4, 2]), ("sr", [4, 3, 2, 1]), ("en", [1, 2, 3, 4])]:
            for seq, page in enumerate(pages):
                db.add(knowledge.EquipmentDocChunk(doc_id=doc["id"], lang=lang, page=page, seq=seq,
                                                   text="Relay " + (lang or "source")))
        db.commit()

    def hits(expected, **params):
        result = client.get(root + "/search", headers=admin_h, params={"q": "relay", **params}).json()
        item, = result["items"]
        assert item["total_pages_matched"] == len(expected)
        limit = 500 if "doc_id" in params else 5
        assert result["truncated"] == (len(expected) > limit)
        assert [(h["lang"], h["page"]) for h in item["hits"]] == expected[:limit]

    original = [(None, 2), (None, 4)]
    all_hits = original + [("en", 1), ("en", 3), ("sr", 1), ("sr", 3)]
    hits(all_hits)
    hits(all_hits, doc_id=doc["id"])
    hits(original, lang="original")
    for lang in ("en", "sr"):
        hits([(lang, n) for n in range(1, 5)], lang=lang)
    assert not client.get(root + "/search?q=source+sr", headers=admin_h).json()["items"]
    assert client.get(root + "/search?q=relay&lang=zh", headers=admin_h).status_code == 422


def test_cad_original(client, admin_h, equip, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from app import assistant
    from app.models import AuditLog, EquipmentDocChunk

    monkeypatch.setattr(knowledge, "_extract", lambda *_: pytest.fail("CAD 不在服务器抽文字"))
    root = f"/api/equipment/{equip['id']}/docs"
    file = ("plan.DWG", equip["code"].encode())
    doc = client.post(root, headers=admin_h, files={"file": file}).json()
    assert doc["text_status"] == "unread"
    did = doc["id"]
    path = f"/api/equipment/docs/{did}"
    member = _member_h(client, admin_h)
    assert not client.get(root, headers=member).json()["can_upload"]
    items = [["球磨机   电源", ""], ["QF-123", ""], ["QF-123", ""], ["球磨机   电源", "Power"]]

    def submit(data):
        return client.put(path + "/cad-text", headers=member, json={"items": data}).json()

    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(submit, [items, items])) == [{"text_status": "ok", "langs": []}] * 2
    assert submit([["改动", ""]]) == submit(items) == {"text_status": "ok", "langs": []}
    original = "球磨机 电源\nQF-123\n球磨机 电源"
    row, = client.get(root, headers=member).json()["items"]
    assert row["text_status"] == "ok" and row["text_chars"] == len(original)
    with SessionLocal() as db:
        part, = db.query(EquipmentDocChunk).filter_by(doc_id=did).all()
        assert (part.text, part.page, part.lang) == (original, None, None)
        log, = db.query(AuditLog).filter_by(entity="equipment_doc", entity_id=str(did), field="cad_text").all()
        assert log.extra["texts"] == 3 and log.user_id != db.get(EquipmentDoc, did).created_by
        ctx = assistant.Ctx(db, None, None, equip["department_id"], "zh")
        hits = assistant.tool_search_documents(ctx, "QF-123", equip["code"])["results"]
        assert hits[0]["text"] == original and ctx.sources["doc", did, None]["page"] is None

    other = client.post("/api/equipment", headers=admin_h, json={
        "code": "cad-" + equip["code"], "name": {"en": "Other"}, "lang": "en"}).json()
    other_root = f"/api/equipment/{other['id']}/docs"
    copy = client.post(other_root, headers=admin_h, files={"file": file}).json()
    assert copy["text_status"] == "unread"
    with SessionLocal() as db:
        assert db.get(EquipmentDoc, did).path == db.get(EquipmentDoc, copy["id"]).path
    assert not client.get(other_root + "/search?q=QF-123", headers=member).json()["items"]
    copy_url = f"/api/equipment/docs/{copy['id']}/cad-text"
    assert client.put(copy_url, headers=member, json={"items": items}).json()["text_status"] == "ok"
    client.delete(path, headers=admin_h)
    assert client.put(path + "/cad-text", headers=member, json={"items": items}).status_code == 404
    assert not client.get(root + "/search?q=QF-123", headers=member).json()["items"]
    assert client.get(other_root + "/search?q=QF-123", headers=member).json()["items"]
    with SessionLocal() as db:
        assert not knowledge.search(db, "QF-123", [equip["id"]])


def test_cad_empty_and_validation(client, admin_h, equip):
    root = f"/api/equipment/{equip['id']}/docs"
    for name in ("a.png", "a.txt", "a.dxf"):
        doc = client.post(root, headers=admin_h, files={"file": (name, name.encode())}).json()
        url = f"/api/equipment/docs/{doc['id']}/cad-text"
        if name != "a.dxf":
            assert client.put(url, headers=admin_h, json={"items": []}).status_code == 400
    assert doc["text_status"] == "unread"
    assert client.put(url, json={"items": []}).status_code == 401
    for items in [[["", ""]], [["x" * 20001, ""]], [["x", "y" * 301]], [["x"]], [["x", ""]] * 50001]:
        assert client.put(url, headers=admin_h, json={"items": items}).status_code == 422
    for items in [[], [["长" * 20000, "y" * 300]]]:
        assert client.put(url, headers=admin_h, json={"items": items}).json() == {"text_status": "none", "langs": []}


def test_cad_migration(engine):
    from alembic import command
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app import migrate
    from app.models import EquipmentDocChunk
    from .test_migrations import _seed

    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0071")
        _seed(c)
        # 0071 还没有厂部，按当时的设备表写入。
        c.execute(text("INSERT INTO equipment (id, code, source_lang, translation_status, created_by, updated_by, "
                       "created_at, updated_at) VALUES (1, 'CAD', 'en', 'pending', 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"))
        with Session(c) as db:
            for i, ext in enumerate(["acad", "dxf", "pdf"], 1):
                db.add(EquipmentDoc(id=i, equipment_id=1, title=ext, filename=ext, path=ext, size=1,
                                    content_type="application/" + ext, created_by=1))
            db.commit()
        command.upgrade(cfg, "0072")
        assert c.execute(text("SELECT text_status FROM equipment_docs ORDER BY id")).scalars().all() == [
            "unread", "unread", "none"]
        c.execute(text("UPDATE equipment_docs SET text_status='ok', text_chars=3 WHERE id IN (1,3)"))
        with Session(c) as db:
            for did in (1, 3):
                for lang in (None, "en"):
                    db.add(EquipmentDocChunk(doc_id=did, seq=0, text="abc", lang=lang))
            db.commit()
        command.downgrade(cfg, "0071")
        assert c.execute(text("SELECT text_status, text_chars FROM equipment_docs ORDER BY id")).all() == [
            ("none", 0), ("none", 0), ("ok", 3)]
        assert c.execute(text("SELECT doc_id FROM equipment_doc_chunks")).scalars().all() == [3, 3]
