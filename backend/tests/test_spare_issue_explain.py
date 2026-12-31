"""「问题出在哪里」、只重查一条，以及抽出共用规则后全部自检的结果不变。"""
from uuid import uuid4

import pytest
from sqlalchemy import select

from app import alerts, spare_issue_service
from app.db import SessionLocal
from app.models import AuditLog, Equipment, SpareIssue
from .test_spare_issues import BASE, check, issues, user_headers
from .test_spares import api_part, api_receive, spare_workshop  # noqa: F401


@pytest.fixture(autouse=True)
def quiet_health(monkeypatch):
    monkeypatch.setattr(alerts, "current", lambda _now: [])


def add_equipment(client, headers, **fields):
    response = client.post("/api/equipment", headers=headers, json={
        "code": "EX-" + uuid4().hex[:10], "name": {"zh": "测试设备", "sr": "Test", "en": "Test"}, **fields})
    assert response.status_code == 201, response.text
    return response.json()


def add_item(client, w, name="部件", eid=None, **fields):
    eid = eid or w["equipment"]["id"]
    response = client.post(f"/api/equipment/{eid}/parts", headers=w["h"], json={"name": {"zh": name}, **fields})
    assert response.status_code == 201, response.text
    return next(p for p in response.json() if p["name"]["zh"] == name)


def row_of(client, w, code, **match):
    return next(r for r in issues(client, w) if r["raw"].get("check_code") == code
                and all(r["raw"].get(k) == v for k, v in match.items()))


def explain(client, w, row, headers=None):
    response = client.get(f"{BASE}/issues/{row['id']}/explain", headers=headers or w["h"])
    assert response.status_code == 200, response.text
    return response.json()


def recheck(client, w, row, headers=None):
    response = client.post(f"{BASE}/issues/{row['id']}/recheck", headers=headers or w["h"])
    assert response.status_code == 200, response.text
    return response.json()


def changed_text(pieces):
    return "".join(p["text"] for p in pieces if p["changed"])


def scenario(client, w):
    """六种能单独重查的问题各一条以上，另有几个没问题的。"""
    stopped = add_equipment(client, w["h"])
    ids = {
        "no_part": api_part(client, w, code="A1", name={"zh": "甲"}, model="QX-100", manufacturer="Acme",
                            equipment_ids=[w["equipment"]["id"], stopped["id"]])["id"],
        "missing": api_part(client, w, code="A2", name={"zh": "乙"}, model="", equipment_ids=[])["id"],
        "dup_a": api_part(client, w, code="A3", name={"zh": "丙"}, model="DD-7", manufacturer="Acme", equipment_ids=[])["id"],
        "dup_b": api_part(client, w, code="A4", name={"zh": "丙"}, model="DD-7", equipment_ids=[])["id"],
        "stopped": stopped["id"], "machine": w["equipment"]["id"]}
    ids["no_model"] = add_item(client, w, "没型号")["id"]
    ids["no_spare"] = add_item(client, w, "没备件", model="ZZ-999", manufacturer="Acme")["id"]
    add_item(client, w, "对得上", model="dd-7")
    add_item(client, w, "不需要", no_spare=True)
    response = client.patch(f"/api/equipment/{stopped['id']}", headers=w["h"], json={"is_active": False})
    assert response.status_code == 200, response.text
    return ids


def findings(client, w):
    return {r["source_key"]: (r["category"], r["problem"], r["spare_id"], r["equipment_id"], r["status"],
                              {k: v for k, v in r["raw"].items() if k != "identity"}) for r in issues(client, w)}


def test_full_self_check_results_are_unchanged(client, spare_workshop):  # noqa: F811
    """期望值是在抽出共用规则之前的代码上核对过的，一个字都不能变（指纹按它们算）。"""
    w = spare_workshop
    i = scenario(client, w)
    result = check(client, w)
    m = i["machine"]

    def raw(module, kind, ident, code, **more):
        return {"module": module, "object_type": kind, "object_id": ident, "check_code": code, **more}

    a, b = i["dup_a"], i["dup_b"]
    names = lambda zh: {"zh": zh, "sr": None, "en": None}  # noqa: E731
    expected = {
        f"check:spares:part:{i['no_part']}:no_part": (
            "equipment", "备件找不到对应的设备部件（型号、厂家一样的）", i["no_part"], None, "open",
            raw("spares", "part", i["no_part"], "no_part", model="QX-100", manufacturer="Acme",
                inactive_equipment_ids=[i["stopped"]])),
        f"check:spares:part:{i['no_part']}:equipment_mapping": (
            "equipment", "备件适用设备包含停用、异车间或不存在的设备，需核对", i["no_part"], None, "open",
            raw("spares", "part", i["no_part"], "equipment_mapping", equipment_ids=[i["stopped"]])),
        f"check:spares:part:{i['missing']}:missing_fields": (
            "data", "备件资料缺少：规格型号", i["missing"], None, "open",
            raw("spares", "part", i["missing"], "missing_fields", missing_fields=["规格型号"])),
        f"check:spares:part:{a}-{b}:duplicate": (
            "data", "疑似重复备件 A3 / A4", a, None, "open",
            raw("spares", "part", f"{a}-{b}", "duplicate", ids=[a, b], codes=["A3", "A4"], basis="partial", conflicts=[])),
        f"check:equipment:equipment_part:{i['no_model']}:no_model": (
            "equipment", "设备部件没填型号规格，找不到对应的备件", None, m, "open",
            raw("equipment", "equipment_part", i["no_model"], "no_model", equipment_id=m, part_name=names("没型号"),
                model="", manufacturer="")),
        f"check:equipment:equipment_part:{i['no_spare']}:no_spare": (
            "equipment", "设备部件没有对应的备件（型号、厂家一样的）", None, m, "open",
            raw("equipment", "equipment_part", i["no_spare"], "no_spare", equipment_id=m, part_name=names("没备件"),
                model="ZZ-999", manufacturer="Acme")),
    }
    assert findings(client, w) == expected
    assert (result["created"], result["updated"], result["resolved"], result["open_count"]) == (6, 0, 0, 6)
    again = check(client, w)
    assert (again["created"], again["updated"], again["resolved"]) == (0, 0, 0)


def test_single_recheck_agrees_with_the_full_check(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    scenario(client, w)
    check(client, w)
    before = findings(client, w)
    with SessionLocal() as db:
        logs = db.query(AuditLog).filter_by(entity="spare_issue").count()
    for row in issues(client, w):
        assert recheck(client, w, row)["present"] is True
        assert explain(client, w, row)["present"] is True
    assert findings(client, w) == before
    with SessionLocal() as db:  # 没有变化就不写操作记录
        assert db.query(AuditLog).filter_by(entity="spare_issue").count() == logs


def test_no_part_explains_equipment_and_similar_parts_then_closes(client, spare_workshop, admin_h):  # noqa: F811
    w = spare_workshop
    machine = w["equipment"]["id"]
    stopped = add_equipment(client, w["h"])
    part = api_part(client, w, model="6ES7511-1AK02-0AB0", manufacturer="Acme Europe", order_number="6ES7511-1AK02-0AB0",
                    equipment_ids=[machine, stopped["id"]])
    same = add_item(client, w, "同型号", model="6ES7511-1AK02-0AB0", manufacturer="Acme")
    near = add_item(client, w, "差一位", model="6ES7511-1AK01-0AB0", manufacturer="Acme Europe")
    add_item(client, w, "不相干", model="LC1D09", manufacturer="Acme Europe")
    client.patch(f"/api/equipment/{stopped['id']}", headers=w["h"], json={"is_active": False})
    check(client, w)
    row = row_of(client, w, "no_part", object_id=part["id"])
    data = explain(client, w, row)
    assert data["type"] == "part.no_part" and data["can_manage"] is True
    assert {(e["code"], tuple(e["states"]), e["usable"]) for e in data["equipment"]} == {
        (stopped["code"], ("inactive",), False), (w["equipment"]["code"], ("active",), True)}
    first, second = data["candidates"]
    assert first["part"]["id"] == same["id"] and first["part"]["equipment"]["code"] == w["equipment"]["code"]
    assert (first["compare"]["model_differs"], first["compare"]["maker"]) == (False, "different")
    assert second["part"]["id"] == near["id"] and second["part"]["can_manage"] is True
    assert (second["compare"]["model_differs"], second["compare"]["maker"]) == (True, "same")
    assert (changed_text(second["compare"]["spare_model"]), changed_text(second["compare"]["part_model"])) == ("2", "1")
    # 订货号和型号填的是同一个号，改型号要一起改
    assert second["compare"]["order_follows"] is True

    member = user_headers(client, w, admin_h)
    seen = explain(client, w, row, member)
    assert seen["can_manage"] is False and not any(c["part"]["can_manage"] for c in seen["candidates"])

    fixed = client.patch(f"/api/equipment/{machine}/parts/{same['id']}", headers=w["h"], json={"manufacturer": "Acme Europe"})
    assert fixed.status_code == 200
    assert explain(client, w, row)["present"] is False
    result = recheck(client, w, row)
    assert result["present"] is False and result["issue"]["status"] == "resolved"
    with SessionLocal() as db:
        stored = db.get(SpareIssue, row["id"])
        assert stored.ack_signature is None and stored.resolved_by
        assert db.scalar(select(AuditLog.id).where(AuditLog.entity == "spare_issue", AuditLog.entity_id == str(row["id"]),
                                                   AuditLog.field == "status", AuditLog.new_value == "resolved"))
    # 只查这一条：同一个备件的另一条（适用设备含停用设备）不受影响
    assert row_of(client, w, "equipment_mapping", object_id=part["id"])["status"] == "open"


def test_no_similar_model_and_limit_of_five(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    lonely = api_part(client, w, name={"zh": "孤"}, model="QWZ-88-LONELY", equipment_ids=[])
    crowded = api_part(client, w, name={"zh": "挤"}, model="KM-12345-A", equipment_ids=[])
    for n in range(7):
        add_item(client, w, f"部件{n}", model=f"KM-12345-A{n}")
    check(client, w)
    assert explain(client, w, row_of(client, w, "no_part", object_id=lonely["id"]))["candidates"] == []
    assert len(explain(client, w, row_of(client, w, "no_part", object_id=crowded["id"]))["candidates"]) == 5


def test_equipment_part_issues(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    spare = api_part(client, w, model="6ES7511-1AK02-0AB0", manufacturer="Siemens", equipment_ids=[])
    short = add_item(client, w, "少一位", model="6ES7511-1AK02-0AB", manufacturer="siemens")
    empty = add_item(client, w, "没型号")
    check(client, w)
    row = row_of(client, w, "no_spare", object_id=short["id"])
    data = explain(client, w, row)
    assert data["part"]["equipment"]["code"] == w["equipment"]["code"]
    [candidate] = data["candidates"]
    assert candidate["spare"]["id"] == spare["id"] and candidate["compare"]["maker"] == "same"
    assert changed_text(candidate["compare"]["spare_model"]) == "0" and changed_text(candidate["compare"]["part_model"]) == ""
    url = f"/api/equipment/{w['equipment']['id']}/parts/"
    client.patch(url + str(short["id"]), headers=w["h"], json={"model": "6ES7511-1AK02-0AB0"})
    assert recheck(client, w, row)["present"] is False

    row = row_of(client, w, "no_model", object_id=empty["id"])
    data = explain(client, w, row)
    assert data["type"] == "equipment_part.no_model" and data["part"]["name"]["zh"] == "没型号"
    client.patch(url + str(empty["id"]), headers=w["h"], json={"no_spare": True})
    assert recheck(client, w, row)["issue"]["status"] == "resolved"


def test_equipment_mapping_states_and_removing_invalid_equipment(client, spare_workshop, admin_h):  # noqa: F811
    w = spare_workshop
    other = client.post("/api/departments", headers=admin_h, json={"name_zh": "别的车间 " + uuid4().hex[:8]}).json()
    foreign = add_equipment(client, {**admin_h, "X-Department": str(other["id"])})
    shared, stopped = add_equipment(client, w["h"]), add_equipment(client, w["h"])
    machine = w["equipment"]["id"]
    part = api_part(client, w, equipment_ids=[machine, shared["id"], stopped["id"]])
    with SessionLocal() as db:
        db.get(Equipment, shared["id"]).department_id = None
        db.get(Equipment, stopped["id"]).is_active = False
        db.connection().exec_driver_sql(
            f"INSERT INTO spare_equipment (spare_id, equipment_id) VALUES ({part['id']}, {foreign['id']})")
        db.commit()
    check(client, w)
    row = row_of(client, w, "equipment_mapping", object_id=part["id"])
    states = {e["id"]: (e["states"], e["usable"]) for e in explain(client, w, row)["equipment"]}
    assert states == {machine: (["active"], True), shared["id"]: (["shared"], False),
                      stopped["id"]: (["inactive"], False), foreign["id"]: (["other_department"], False)}
    links = client.get(f"{BASE}/{part['id']}/equipment-links", headers=w["h"]).json()
    assert {e["id"] for e in links if not e["usable"]} == {shared["id"], stopped["id"], foreign["id"]}
    # 没去掉就保存：后端照旧拒绝；去掉以后能保存，重查关闭
    refused = client.patch(f"{BASE}/{part['id']}", headers=w["h"], json={"equipment_ids": list(states)})
    assert refused.status_code == 400
    saved = client.patch(f"{BASE}/{part['id']}", headers=w["h"],
                         json={"equipment_ids": [machine], "drop_missing_equipment": True})
    assert saved.status_code == 200 and saved.json()["equipment_ids"] == [machine]
    assert recheck(client, w, row)["present"] is False


def test_link_to_equipment_that_no_longer_exists(client, spare_workshop):  # noqa: F811
    from app.db import engine
    if engine.dialect.name != "sqlite":
        pytest.skip("PostgreSQL 的外键不允许造出这种数据")
    w = spare_workshop
    part = api_part(client, w)
    ghost = 987654321

    def orphan(sql):
        raw = engine.raw_connection()
        try:
            raw.execute("PRAGMA foreign_keys=OFF")
            raw.execute(sql)
            raw.commit()
            raw.execute("PRAGMA foreign_keys=ON")
        finally:
            raw.close()

    orphan(f"INSERT INTO spare_equipment (spare_id, equipment_id) VALUES ({part['id']}, {ghost})")
    check(client, w)
    row = row_of(client, w, "equipment_mapping", object_id=part["id"])
    missing = [e for e in explain(client, w, row)["equipment"] if not e["usable"]]
    assert [(e["states"], e["code"]) for e in missing] == [(["missing"], None)]
    body = {"equipment_ids": [w["equipment"]["id"]]}
    # 普通保存不会悄悄删掉
    assert client.patch(f"{BASE}/{part['id']}", headers=w["h"], json=body).status_code == 200
    assert recheck(client, w, row)["present"] is True
    assert client.patch(f"{BASE}/{part['id']}", headers=w["h"], json={**body, "drop_missing_equipment": True}).status_code == 200
    assert recheck(client, w, row)["present"] is False


def test_duplicate_and_missing_fields(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    a = api_part(client, w, name={"zh": "接触器"}, model="DUP-1", manufacturer="Acme", equipment_ids=[])
    b = api_part(client, w, name={"zh": "接触器"}, model="dup-1", equipment_ids=[], unit="set")
    api_receive(client, w, a, 3)
    blank = api_part(client, w, name={"zh": "缺型号"}, model="", equipment_ids=[])
    check(client, w)
    row = row_of(client, w, "duplicate")
    data = explain(client, w, row)
    assert [p["id"] for p in data["spares"]] == [a["id"], b["id"]]
    assert {r["field"]: r["state"] for r in data["rows"]} == {
        "name": "same", "model": "same", "manufacturer": "missing", "order_number": "missing",
        "unit": "different", "quantity": "different"}
    client.patch(f"{BASE}/{b['id']}", headers=w["h"], json={"model": "OTHER-9"})
    assert recheck(client, w, row)["present"] is False

    row = row_of(client, w, "missing_fields", object_id=blank["id"])
    assert explain(client, w, row)["missing"] == ["model"]
    client.patch(f"{BASE}/{blank['id']}", headers=w["h"], json={"model": "FILLED-1"})
    assert recheck(client, w, row)["present"] is False


def test_other_types_and_manual_records_are_read_only(client, spare_workshop):  # noqa: F811
    from .test_spares import api_task
    from app.models import Task
    w = spare_workshop
    task = api_task(client, w)
    with SessionLocal() as db:
        db.get(Task, task["id"]).status = "done"  # 没有开始、结束时间
        db.commit()
    manual = client.post(BASE + "/issues", headers=w["h"], json={"problem": "人工记录", "source_file": "a.xlsx"}).json()
    check(client, w)
    row = row_of(client, w, "state_time")
    data = explain(client, w, row)
    assert data["type"] == "other" and data["present"] is None and data["object"]["name"]["zh"] == "更换球磨机模块"
    data = explain(client, w, manual)
    assert data["type"] == "other" and data["object"] is None
    for item in (row, manual):
        response = client.post(f"{BASE}/issues/{item['id']}/recheck", headers=w["h"])
        assert response.status_code == 400
        assert next(r for r in issues(client, w) if r["id"] == item["id"])["status"] == "open"


def test_permissions_scope_and_visibility(client, spare_workshop, admin_h):  # noqa: F811
    w = spare_workshop
    api_part(client, w, name={"zh": "权限"}, model="", equipment_ids=[])
    check(client, w)
    row = row_of(client, w, "missing_fields")
    url = f"{BASE}/issues/{row['id']}"
    assert client.get(url + "/explain").status_code == 401
    assert client.post(url + "/recheck").status_code == 401
    member, manager = user_headers(client, w, admin_h), user_headers(client, w, admin_h, manage=True)
    assert client.get(url + "/explain", headers=member).status_code == 200
    assert client.post(url + "/recheck", headers=member).status_code == 403
    assert client.post(url + "/recheck", headers=manager).status_code == 200
    other = client.post("/api/departments", headers=admin_h, json={"name_zh": "Another " + uuid4().hex[:8]}).json()
    foreign = {**admin_h, "X-Department": str(other["id"])}
    assert client.get(url + "/explain", headers=foreign).status_code == 404
    assert client.post(url + "/recheck", headers=foreign).status_code == 404
    with SessionLocal() as db:
        db.get(SpareIssue, row["id"]).visibility = "admin"
        db.commit()
    assert client.get(url + "/explain", headers=manager).status_code == 404
    assert client.post(url + "/recheck", headers=manager).status_code == 404
    assert client.get(url + "/explain", headers=w["h"]).status_code == 200


def test_explaining_writes_nothing(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    scenario(client, w)
    check(client, w)

    def state():
        with SessionLocal() as db:
            return ([(r.id, r.raw, r.source_key, r.ack_signature, r.status, r.updated_at)
                     for r in db.scalars(select(SpareIssue).order_by(SpareIssue.id))], db.query(AuditLog).count())

    before = state()
    for row in issues(client, w):
        explain(client, w, row)
    assert state() == before


def test_acknowledged_issue_stays_resolved_on_recheck(client, spare_workshop):  # noqa: F811
    w = spare_workshop
    api_part(client, w, name={"zh": "已确认"}, model="", equipment_ids=[])
    check(client, w)
    row = row_of(client, w, "missing_fields")
    client.patch(f"{BASE}/issues/{row['id']}", headers=w["h"], json={"status": "resolved"})
    result = recheck(client, w, row)
    assert result["present"] is True and result["issue"]["status"] == "resolved"


def test_model_similarity_rules():
    from app.spare_issue_explain import diff, similarity
    assert similarity("6ES7 511-1AK02", "6es7511.1ak02") == 1
    assert similarity("KM-12345", "KM-12345-LONG-SUFFIX") >= 0.8  # 互为前缀
    assert similarity("6", "6ES7511-1AK02") == 0
    assert similarity("ABC", "") == 0 and similarity("LC1D09", "6ES7511") == 0
    left, right = diff("ab 12", "AB13")
    assert (changed_text(left), changed_text(right)) == ("2", "3")
    assert "".join(p["text"] for p in left) == "ab 12"
    assert spare_issue_service.SINGLE_CHECKS
