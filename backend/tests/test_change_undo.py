"""防手误保护（用户 2026-12-28）：撤销本次修改、防止互相覆盖、操作记录里的「旧值 → 新值」。"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app import alerts, translation_service, translator
from app.db import SessionLocal
from app.models import AuditLog, Equipment, EquipmentPart, SpareEquipment, SparePart
from .test_spare_issue_explain import add_equipment, add_item, recheck, row_of
from .test_spare_issues import BASE, check, issues, user_headers
from .test_spares import api_part, api_receive, api_stock, spare_workshop  # noqa: F401

CONFLICT = "record changed by others"


@pytest.fixture(autouse=True)
def quiet_health(monkeypatch):
    monkeypatch.setattr(alerts, "current", lambda _now: [])


@pytest.fixture
def translations(monkeypatch):
    """假的翻译：译名 = 原文 + 语言，看得出是按哪个原文翻的。"""
    monkeypatch.setattr(translator, "is_configured", lambda: True)
    monkeypatch.setattr(translation_service, "client_factory", lambda: nullcontext())
    monkeypatch.setattr(translator, "translate", lambda text, glossary, client=None: {
        lang: text if lang == "zh" else f"{text}-{lang}" for lang in ("zh", "sr", "en")})
    monkeypatch.setattr(translation_service, "enqueue_spare", translation_service.translate_spare)


def edit(client, w, part, headers=None, **body):
    r = client.patch(f"{BASE}/{part['id']}", headers=headers or w["h"], json=body)
    assert r.status_code == 200, r.text
    return r.headers.get("X-Change-Id"), r.json()


def edit_item(client, w, item, headers=None, eid=None, **body):
    r = client.patch(f"/api/equipment/{eid or w['equipment']['id']}/parts/{item['id']}", headers=headers or w["h"],
                     json={"quantity": item["quantity"], **body})
    assert r.status_code == 200, r.text
    return r.headers.get("X-Change-Id"), next(p for p in r.json() if p["id"] == item["id"])


def undo(client, h, kind, ident, change, method="post"):
    return getattr(client, method)(f"/api/undo/{kind}/{ident}/{change}", headers=h)


def refused(response, status, detail=None):
    assert response.status_code == status, response.text
    if detail:
        assert response.json()["detail"] == detail


def item_now(client, w, item):
    rows = client.get(f"/api/equipment/{w['equipment']['id']}/parts", headers=w["h"]).json()
    return next(p for p in rows if p["id"] == item["id"])


# ---------- 撤销 ----------

def test_undo_spare_previews_restores_and_only_once(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    second = add_equipment(client, w["h"])
    part = api_part(client, w, model="M-1", manufacturer="Acme", minimum_qty=2)
    change, saved = edit(client, w, part, model="M-2", equipment_ids=[second["id"]], minimum_qty=5, is_active=False,
                         no_part_note="不用")
    assert change and saved["model"] == "M-2"
    r = undo(client, w["h"], "spare", part["id"], change, "get")
    assert r.status_code == 200, r.text
    shown = {c["field"]: c for c in r.json()["changes"]}
    assert set(shown) == {"model", "equipment", "minimum_qty", "is_active", "no_part_note"}
    assert (shown["model"]["old"], shown["model"]["new"]) == ("M-2", "M-1")
    assert [e["code"] for e in shown["equipment"]["added"]] == [w["equipment"]["code"]]
    assert [e["code"] for e in shown["equipment"]["removed"]] == [second["code"]]
    assert "id" not in shown["equipment"]["added"][0]
    assert api_stock(client, w, part)["model"] == "M-2"  # 只是预览

    assert undo(client, w["h"], "spare", part["id"], change).status_code == 200
    now = api_stock(client, w, part)
    for key in ("code", "name", "model", "manufacturer", "minimum_qty", "equipment_ids", "is_active", "no_part_note", "note"):
        assert now[key] == part[key], key
    refused(undo(client, w["h"], "spare", part["id"], change), 409, "change already undone")
    with SessionLocal() as db:
        row = db.scalars(select(AuditLog).where(AuditLog.entity == "spare_part", AuditLog.entity_id == str(part["id"]))
                         .order_by(AuditLog.id.desc())).first()
        assert row.action == "undo" and row.extra == {"undo_of": change}


def test_undo_refused_after_someone_else_changed_it_but_other_fields_are_fine(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    part = api_part(client, w, model="M-1", manufacturer="Acme")
    change, _ = edit(client, w, part, model="M-2")
    edit(client, w, part, manufacturer="Other")
    assert undo(client, w["h"], "spare", part["id"], change, "get").status_code == 200
    edit(client, w, part, model="M-3")
    refused(undo(client, w["h"], "spare", part["id"], change, "get"), 409, CONFLICT)
    refused(undo(client, w["h"], "spare", part["id"], change), 409, CONFLICT)
    now = api_stock(client, w, part)
    assert (now["model"], now["manufacturer"]) == ("M-3", "Other")


def test_undo_keeps_changes_others_made_to_other_fields(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    part = api_part(client, w, model="M-1", manufacturer="Acme")
    change, _ = edit(client, w, part, model="M-2")
    edit(client, w, part, manufacturer="Other")
    assert undo(client, w["h"], "spare", part["id"], change).status_code == 200
    now = api_stock(client, w, part)
    assert (now["model"], now["manufacturer"]) == ("M-1", "Other")


def test_undo_needs_the_same_person_permission_and_workshop(client, spare_workshop, admin_h):  # noqa: F811
    w = spare_workshop
    manager, viewer = user_headers(client, w, admin_h, manage=True), user_headers(client, w, admin_h)
    part = api_part(client, w, model="M-1")
    change, _ = edit(client, w, part, model="M-2")
    own, _ = edit(client, w, part, headers=manager, manufacturer="Mine")
    url = f"/api/undo/spare/{part['id']}/{change}"
    for method in ("get", "post"):
        refused(undo(client, manager, "spare", part["id"], change, method), 403,
                "only the person who made the change can undo it")
        refused(undo(client, viewer, "spare", part["id"], change, method), 403)
        assert getattr(client, method)(url).status_code == 401
        refused(undo(client, w["h"], "spare", part["id"], uuid4().hex, method), 404, "change not found")
    # 别的车间看不到这个备件
    other = client.post("/api/departments", headers=admin_h, json={"name_en": "Other " + uuid4().hex[:8]}).json()["id"]
    refused(undo(client, {**admin_h, "X-Department": str(other)}, "spare", part["id"], change), 404)
    assert undo(client, manager, "spare", part["id"], own).status_code == 200
    # 设备部件：没有设备管理权限的不行
    item = add_item(client, w, model="A")
    change, _ = edit_item(client, w, item, model="B")
    refused(undo(client, manager, "part", item["id"], change), 403)
    assert client.get(f"/api/undo/part/{item['id']}/{change}").status_code == 401
    # 编号对不上对象
    refused(undo(client, w["h"], "spare", part["id"], change), 404, "change not found")
    assert api_stock(client, w, part)["model"] == "M-2"


def test_undo_puts_back_stopped_and_other_workshop_equipment_only_if_it_was_linked(client, spare_workshop, admin_h):  # noqa: F811
    w = spare_workshop
    stopped, moved, never = (add_equipment(client, w["h"]) for _ in range(3))
    part = api_part(client, w, equipment_ids=[w["equipment"]["id"], stopped["id"], moved["id"]])
    other = client.post("/api/departments", headers=admin_h, json={"name_en": "Other " + uuid4().hex[:8]}).json()["id"]
    for machine in (stopped, never):
        assert client.patch(f"/api/equipment/{machine['id']}", headers=w["h"], json={"is_active": False}).status_code == 200
    with SessionLocal() as db:
        db.get(Equipment, moved["id"]).department_id = other
        db.commit()
    change, _ = edit(client, w, part, equipment_ids=[w["equipment"]["id"]])
    # 编辑接口照旧不接受停用的、别的车间的设备
    for machine in (stopped, moved, never):
        r = client.patch(f"{BASE}/{part['id']}", headers=w["h"], json={"equipment_ids": [machine["id"]]})
        refused(r, 400, "spare equipment invalid")
    assert undo(client, w["h"], "spare", part["id"], change).status_code == 200
    with SessionLocal() as db:
        linked = set(db.scalars(select(SpareEquipment.equipment_id).where(SpareEquipment.spare_id == part["id"])))
    assert linked == {w["equipment"]["id"], stopped["id"], moved["id"]}


def test_undo_tells_when_equipment_no_longer_exists(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    gone = add_equipment(client, w["h"])
    part = api_part(client, w, model="M-1", equipment_ids=[gone["id"]])
    only, _ = edit(client, w, part, equipment_ids=[])
    assert client.delete(f"/api/equipment/{gone['id']}", headers=w["h"]).status_code == 204
    r = undo(client, w["h"], "spare", part["id"], only, "get").json()
    assert r == {"changes": [], "missing": 1}
    refused(undo(client, w["h"], "spare", part["id"], only), 409, "nothing to undo")
    keep = add_equipment(client, w["h"])
    gone = add_equipment(client, w["h"])
    edit(client, w, part, equipment_ids=[keep["id"], gone["id"]])
    change, _ = edit(client, w, part, equipment_ids=[], model="M-2")
    assert client.delete(f"/api/equipment/{gone['id']}", headers=w["h"]).status_code == 204
    r = undo(client, w["h"], "spare", part["id"], change)
    assert r.status_code == 200 and r.json()["missing"] == 1
    now = api_stock(client, w, part)
    assert (now["model"], now["equipment_ids"]) == ("M-1", [keep["id"]])


def test_undo_respects_code_and_unit_rules(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    part = api_part(client, w, unit="piece")
    change, _ = edit(client, w, part, code="NEW-" + uuid4().hex[:8])
    api_part(client, w, code=part["code"])
    refused(undo(client, w["h"], "spare", part["id"], change), 409, "spare code already exists")
    change, _ = edit(client, w, part, unit="m")
    api_receive(client, w, part)
    refused(undo(client, w["h"], "spare", part["id"], change), 409, "spare unit already used")


def test_translations_of_the_wrong_name_do_not_block_undo_and_do_not_stay(client, spare_workshop, translations):  # noqa: F811
    w = spare_workshop
    part = api_part(client, w, name={"zh": "甲物"}, note={"zh": "好"})
    assert api_stock(client, w, part)["name"] == {"zh": "甲物", "sr": "甲物-sr", "en": "甲物-en"}
    names = api_stock(client, w, part)["name"]
    change, _ = edit(client, w, part, name={"zh": "错名"}, expected={"name": names}, note={"zh": "坏"})
    now = api_stock(client, w, part)
    assert now["name"]["sr"] == "错名-sr" and now["note"]["en"] == "坏-en"
    assert undo(client, w["h"], "spare", part["id"], change).status_code == 200
    now = api_stock(client, w, part)
    assert now["name"] == names and now["note"] == {"zh": "好", "sr": "好-sr", "en": "好-en"}
    # 人工改过译名就算别人改过
    change, _ = edit(client, w, part, name={"zh": "错名"})
    edit(client, w, part, name={"zh": "错名", "sr": "ručno", "en": "manual"})
    refused(undo(client, w["h"], "spare", part["id"], change), 409, CONFLICT)

    item = add_item(client, w, "泵体")
    change, saved = edit_item(client, w, item, name={"zh": "错体"})
    assert saved["name"]["sr"] == "错体-sr"
    assert undo(client, w["h"], "part", item["id"], change).status_code == 200
    assert item_now(client, w, item)["name"] == {"zh": "泵体", "sr": "泵体-sr", "en": "泵体-en"}


def test_undo_equipment_part_and_no_spare(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    item = add_item(client, w, "壬件", model="B-1", manufacturer="Acme", quantity=2)
    change, _ = edit_item(client, w, item, name={"zh": "错"}, model="", manufacturer="X", quantity=3)
    r = undo(client, w["h"], "part", item["id"], change, "get").json()
    assert {(c["field"], c.get("lang")) for c in r["changes"]} == {
        ("name", "zh"), ("model", None), ("manufacturer", None), ("quantity", None)}
    assert undo(client, w["h"], "part", item["id"], change).status_code == 200
    now = item_now(client, w, item)
    assert (now["name"]["zh"], now["model"], now["manufacturer"], now["quantity"]) == ("壬件", "B-1", "Acme", 2)
    check(client, w)
    row = row_of(client, w, "no_spare", object_id=item["id"])
    change, _ = edit_item(client, w, item, no_spare=True)
    assert recheck(client, w, row)["present"] is False
    assert undo(client, w["h"], "part", item["id"], change).status_code == 200
    assert item_now(client, w, item)["no_spare"] is False
    assert row_of(client, w, "no_spare", object_id=item["id"])["status"] == "open"
    # 没有变化的保存没有可撤销的
    assert edit_item(client, w, item, no_spare=False)[0] is None


def test_issues_closed_by_an_accidental_match_reopen_after_undo(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    item = add_item(client, w, "模块", model="ZZ-900")
    part = api_part(client, w, model="ZZ-100")
    twin = api_part(client, w, model="ZZ-900-X", name={"zh": "孪生"})
    check(client, w)
    spare_issue, item_issue = row_of(client, w, "no_part", object_id=part["id"]), row_of(client, w, "no_spare")
    # 手误把型号改成了碰巧对得上的
    change, _ = edit(client, w, part, model="ZZ-900")
    assert recheck(client, w, spare_issue)["present"] is False
    check(client, w)
    status = {r["id"]: r["status"] for r in issues(client, w)}
    assert status[spare_issue["id"]] == status[item_issue["id"]] == "resolved"
    assert undo(client, w["h"], "spare", part["id"], change).status_code == 200
    status = {r["id"]: r["status"] for r in issues(client, w)}
    assert status[spare_issue["id"]] == status[item_issue["id"]] == "open"
    # 改部件碰巧对上另一个备件：两边都要重新打开
    change, _ = edit_item(client, w, item, model="ZZ-900-X")
    check(client, w)
    other = row_of(client, w, "no_part", object_id=twin["id"])
    assert other["status"] == "resolved"
    assert undo(client, w["h"], "part", item["id"], change).status_code == 200
    status = {r["id"]: r["status"] for r in issues(client, w)}
    assert status[other["id"]] == status[item_issue["id"]] == "open"


def test_undo_closes_a_duplicate_caused_by_the_mistake(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    first, second = api_part(client, w, model="AA-1", name={"zh": "同名"}), api_part(client, w, model="AA-2", name={"zh": "同名"})
    change, _ = edit(client, w, second, model="AA-1")
    check(client, w)
    row = row_of(client, w, "duplicate", ids=[first["id"], second["id"]])
    assert undo(client, w["h"], "spare", second["id"], change).status_code == 200
    assert next(r for r in issues(client, w) if r["id"] == row["id"])["status"] == "resolved"


# ---------- 防止互相覆盖 ----------

def test_conflicting_edit_is_refused_without_writing(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    part = api_part(client, w, model="M-1", manufacturer="Acme", note={"zh": "n"})
    url = f"{BASE}/{part['id']}"
    edit(client, w, part, model="THEIRS", minimum_qty=4)
    with SessionLocal() as db:
        before = db.scalar(select(func.count()).select_from(AuditLog))
    for body in ({"model": "MINE", "expected": {"model": "M-1"}},
                 {"minimum_qty": 1, "expected": {"minimum_qty": part["minimum_qty"]}},
                 {"manufacturer": "MINE", "model": "MINE", "expected": {"manufacturer": "Acme", "model": "M-1"}}):
        refused(client.patch(url, headers=w["h"], json=body), 409, CONFLICT)
    edit(client, w, part, equipment_ids=[], note={"zh": "theirs"}, no_part_note="x", is_active=False)
    for field, value, old in (("equipment_ids", [w["equipment"]["id"]], part["equipment_ids"]), ("note", {"zh": "mine"}, part["note"]),
                              ("no_part_note", "mine", ""), ("is_active", True, True)):
        refused(client.patch(url, headers=w["h"], json={field: value, "expected": {field: old}}), 409, CONFLICT)
    now = api_stock(client, w, part)
    assert (now["model"], now["manufacturer"], now["note"]["zh"], now["no_part_note"]) == ("THEIRS", "Acme", "theirs", "x")
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(AuditLog)) == before + 1
    # 别人改的是另一栏：可以保存，两边的都在
    _, now = edit(client, w, part, manufacturer="MINE", expected={"manufacturer": "Acme"})
    assert (now["model"], now["manufacturer"]) == ("THEIRS", "MINE")

    item = add_item(client, w, "轴", model="A-1")
    edit_item(client, w, item, model="A-2")
    r = client.patch(f"/api/equipment/{w['equipment']['id']}/parts/{item['id']}", headers=w["h"],
                     json={"model": "A-3", "expected": {"model": "A-1"}})
    refused(r, 409, CONFLICT)
    assert item_now(client, w, item)["model"] == "A-2"
    edit_item(client, w, item, manufacturer="K", expected={"manufacturer": item["manufacturer"], "name": item["name"]})


def test_requests_without_expected_behave_as_before(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    part, item = api_part(client, w, model="M-1"), add_item(client, w, "轴", model="A-1")
    edit(client, w, part, model="M-2")
    assert edit(client, w, part, model="M-3")[1]["model"] == "M-3"
    edit_item(client, w, item, model="A-2")
    assert edit_item(client, w, item, model="A-3")[1]["model"] == "A-3"


def test_two_people_saving_at_the_same_moment(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    part = api_part(client, w, model="M-0")

    def save(n):
        return client.patch(f"{BASE}/{part['id']}", headers=w["h"], json={"model": f"M-{n}", "expected": {"model": "M-0"}})

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(save, range(1, 5)))
    assert sorted(r.status_code for r in results) == [200, 409, 409, 409]
    winner = next(r.json()["model"] for r in results if r.status_code == 200)
    assert api_stock(client, w, part)["model"] == winner


def test_names_filled_by_the_system_are_not_a_conflict(client, spare_workshop, translations):  # noqa: F811
    w = spare_workshop
    item = add_item(client, w, "癸件")  # 窗口打开时还没有译名，之后系统补上了
    opened = {"zh": "癸件", "sr": None, "en": None}
    _, now = edit_item(client, w, item, name={"zh": "壬件"}, expected={"name": opened})
    assert now["name"] == {"zh": "壬件", "sr": "壬件-sr", "en": "壬件-en"}
    r = client.patch(f"/api/equipment/{w['equipment']['id']}/parts/{item['id']}", headers=w["h"],
                     json={"name": {"zh": "x"}, "expected": {"name": opened}})
    refused(r, 409, CONFLICT)


# ---------- 操作记录 ----------

def test_audit_can_be_searched_by_code_or_name(client, spare_workshop, admin_h, leader_h):  # noqa: F811
    w = spare_workshop
    tag = uuid4().hex[:8]
    machine = add_equipment(client, w["h"], name={"zh": "二号机"})
    part = api_part(client, w, code=f"P_{tag}", name={"zh": "接触器" + tag, "en": "Contactor"}, model="M-1")
    item = add_item(client, w, "按钮" + tag, model="A-1")
    change, _ = edit(client, w, part, model="M-2", equipment_ids=[machine["id"]])
    edit_item(client, w, item, quantity=4, no_spare=True)
    undo(client, w["h"], "spare", part["id"], change)

    def rows(**params):
        r = client.get("/api/audit", headers=admin_h, params=params)
        assert r.status_code == 200, r.text
        return r.json()["items"]

    found = rows(q=f"p_{tag}")
    assert [r["action"] for r in found] == ["undo", "update", "create"]
    assert {r["label"] for r in found} == {f"P_{tag} 接触器{tag}"}
    # 点开看的详情：撤销和修改都有前后两份，内部的撤销编号不给出来
    seen = client.get("/api/audit/detail", headers=admin_h, params={"ids": ",".join(str(r["id"]) for r in found)}).json()
    assert [("M-2" in r["old_value"], "M-1" in r["new_value"]) for r in seen["items"][:1]] == [(True, True)]
    assert not any(set(r["extra"] or {}) & {"change", "undo_of", "names"} for r in seen["items"])
    assert rows(q=f"p_{tag}", lang="en")[0]["label"] == f"P_{tag} Contactor"
    found = rows(q="按钮" + tag, entity="equipment_part")
    assert found[0]["label"] == f"{w['equipment']['code']} · 按钮{tag}"
    assert {r["field"] for r in found if r["action"] == "update"} == {"quantity", "no_spare"}
    assert rows(q="按钮" + tag, entity="spare_part") == []
    assert rows(q=f"P%{tag}") == rows(q=f"Px{tag}") == []  # % 和 _ 按普通字符
    # 删掉的还能按编号、名称找到
    assert client.delete(f"{BASE}/{part['id']}", headers=w["h"]).status_code == 204
    assert client.delete(f"/api/equipment/{w['equipment']['id']}/parts/{item['id']}", headers=w["h"]).status_code == 204
    assert rows(q=f"P_{tag}")[0]["action"] == "delete" and rows(q="按钮" + tag)[0]["action"] == "delete"
    for headers in (leader_h, user_headers(client, w, admin_h, manage=True)):
        assert client.get("/api/audit", headers=headers, params={"q": tag}).status_code == 403


# ---------- 异常提醒搜索 ----------

def test_issue_search_covers_related_records_and_batch_uses_the_same_rows(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    tag = uuid4().hex[:8]
    machine = add_equipment(client, w["h"], code=f"EQ_{tag}", name={"zh": "破碎机" + tag, "sr": "Drobilica" + tag, "en": "Crusher" + tag})
    lonely = api_part(client, w, code=f"L-{tag}", name={"zh": "孤件" + tag, "sr": "Sam" + tag, "en": "Alone" + tag}, model=f"LM-{tag}")
    a = api_part(client, w, code=f"DA-{tag}", name={"zh": "重件" + tag}, model=f"DM-{tag}", equipment_ids=[])
    b = api_part(client, w, code=f"DB-{tag}", name={"zh": "重件" + tag, "en": "Second" + tag}, model=f"DM-{tag}", equipment_ids=[])
    item = add_item(client, w, "手柄" + tag, eid=machine["id"], model=f"IM-{tag}")
    manual = client.post(BASE + "/issues", headers=w["h"], json={
        "client_id": str(uuid4()), "problem": "100%_核对", "raw": {"ids": ["x", "y"], "part_name": "z"}}).json()
    check(client, w)
    by = {(r["raw"].get("check_code"), r["raw"].get("object_id")): r["id"] for r in issues(client, w)}
    pair = by["duplicate", f"{a['id']}-{b['id']}"]
    alone, loose = by["no_part", lonely["id"]], by["no_spare", item["id"]]

    def search(q, **params):
        r = client.get(BASE + "/issues", headers=w["h"], params={"q": q, "page_size": 200, **params})
        assert r.status_code == 200, r.text
        kinds = client.get(BASE + "/issues/kinds", headers=w["h"], params={"q": q, **params}).json()
        assert sum(k["count"] for k in kinds) == r.json()["total"] == len(r.json()["items"])
        return {x["id"] for x in r.json()["items"]}

    for q in (f"l-{tag}", "孤件" + tag, "sam" + tag, "alone" + tag, f"lm-{tag}"):
        assert search(q) == {alone}, q
    for q in (f"eq_{tag}", "破碎机" + tag, "drobilica" + tag, "crusher" + tag, "手柄" + tag, f"im-{tag}"):
        assert search(q) == {loose}, q
    assert search("second" + tag) == {pair, by["no_part", b["id"]]}  # 第二个备件的名称
    assert pair in search(f"db-{tag}") and pair in search("重件" + tag)
    assert search("100%_") == {manual["id"]} == search("%_")
    assert search(f"EQx{tag}") == search(f"L%{tag}") == set()
    # 部件改名后，按现在的名称和提醒里的名称都能找到
    edit_item(client, w, item, eid=machine["id"], name={"zh": "旋钮" + tag})
    assert search("旋钮" + tag) == search("手柄" + tag) == {loose}

    before = {r["id"]: r["status"] for r in issues(client, w)}
    target = search("重件" + tag)
    r = client.post(BASE + "/issues/batch", headers=w["h"], json={
        "filter": {"status": "open", "q": "重件" + tag}, "action": "resolve"})
    assert r.status_code == 200 and r.json()["changed"] == len(target)
    after = {r["id"]: r["status"] for r in issues(client, w)}
    assert {i for i in after if after[i] != before[i]} == target
    r = client.post(BASE + "/issues/batch", headers=w["h"], json={"filter": {"status": "open", "q": "%"}, "action": "resolve"})
    assert r.json()["changed"] == 1  # 只有真的写了 % 的那条
