"""Equipment part management, task classification and chain statistics."""

import io
import json
from datetime import date, timedelta

import pytest
from openpyxl import load_workbook

from app import translator
from app.db import SessionLocal
from app.models import EquipmentPart, Translation
from app.routers.export import build_workbook

from .test_equipment import _xlsx
from .test_equipment_stats import eq
from .test_translation import fake, new_task  # noqa: F401


def part(client, headers, equipment, name):
    response = client.post(f"/api/equipment/{equipment}/parts", headers=headers, json={"name": name})
    assert response.status_code == 201, response.text
    return next(p for p in response.json() if all(p["name"][lang] == text for lang, text in name.items()))


def edit(client, headers, task_id, **changes):
    response = client.patch(f"/api/tasks/{task_id}", headers=headers, json=changes)
    assert response.status_code == 200, response.text
    return response.json()


def test_part_crud_and_copy(client, admin_h, leader_h, fake):
    src = eq(client, admin_h, "PART-SRC", "球磨机")
    dst = eq(client, admin_h, "PART-DST", "输送机")
    base = f"/api/equipment/{src}/parts"
    motor = part(client, leader_h, src, {"zh": "电机"})
    seal = part(client, leader_h, src, {"en": "Seal"})
    assert motor["name"]["en"] == "[en]电机"
    worker = client.post("/api/workers", headers=admin_h, json={"name": "Parts member", "team_id": 1}).json()
    account = client.put(f"/api/workers/{worker['id']}/account", headers=admin_h, json={"password": "1111"}).json()
    token = client.post("/api/auth/pin", json={"user_id": account["user_id"], "pin": "1111"}).json()["access_token"]
    member = {"Authorization": f"Bearer {token}"}
    client.post("/api/auth/change-password", headers=member, json={"old_password": "1111", "new_password": "2222"})
    assert client.get(base, headers=member).status_code == 200
    assert client.post(base, headers=member, json={"name": {"en": "Belt"}}).status_code == 403
    assert client.patch(f"{base}/{motor['id']}", headers=member, json={"sort_order": 9}).status_code == 403
    assert client.delete(f"{base}/{motor['id']}", headers=member).status_code == 403
    assert client.post(f"/api/equipment/{dst}/parts/copy", headers=member, json={"equipment_id": src}).status_code == 403
    invalid = client.put(f"{base}/order", headers=leader_h, json=[seal["id"], seal["id"]])
    assert invalid.status_code == 409
    order = client.put(f"{base}/order", headers=leader_h, json=[seal["id"], motor["id"]])
    assert [p["id"] for p in order.json()] == [seal["id"], motor["id"]]
    url = f"{base}/{seal['id']}"
    assert client.patch(url, headers=leader_h, json={"is_active": False}).status_code == 409
    renamed = client.patch(url, headers=leader_h, json={"name": {"sr": "Заптивка"}}).json()[0]
    assert renamed["name"]["sr"] == "Zaptivka"
    assert renamed["quantity"] == 1
    for invalid in (0, -1, 1.5, True, None):
        assert client.patch(url, headers=leader_h, json={"quantity": invalid}).status_code == 422
    assert client.patch(url, headers=leader_h, json={"quantity": 4}).json()[0]["quantity"] == 4
    assert client.patch(url, headers=leader_h, json={"model": "6205"}).json()[0]["quantity"] == 4
    tk = new_task(client, leader_h, equipment_id=src)
    edit(client, leader_h, tk["id"], equipment_part_id=motor["id"])
    url = f"{base}/{motor['id']}"
    assert client.delete(url, headers=leader_h).status_code == 409
    assert client.patch(url, headers=leader_h, json={"is_active": False}).json()[1]["is_active"] is False

    for _ in range(2):
        copied = client.post(f"/api/equipment/{dst}/parts/copy", headers=leader_h, json={"equipment_id": src})
        assert copied.status_code == 200, copied.text
        assert [p["name"] for p in copied.json()] == [renamed["name"]]
        assert copied.json()[0]["id"] != seal["id"]
        assert copied.json()[0]["quantity"] == 4
    assert client.delete(f"{base}/{seal['id']}", headers=leader_h).status_code == 204
    copied_id = copied.json()[0]["id"]
    assert client.delete(f"/api/equipment/{dst}", headers=admin_h).status_code == 204
    with SessionLocal() as db:
        assert db.get(EquipmentPart, copied_id) is None


def test_parts_xlsx(client, admin_h):
    # 测试没有译文时的导出回退，隔离其他用例翻过的同名部件。
    with SessionLocal.begin() as db:
        db.query(Translation).filter(Translation.text.in_(["Motor", "Ventil", "Zaptivka", "Rotor", "Senzor"])).delete()

    def upload(rows, dry=False):
        return client.post("/api/equipment/import/xlsx", headers=admin_h,
                           data={"lang": "sr", "dry_run": str(dry).lower()},
                           files={"file": ("parts.xlsx", _xlsx(rows))}).json()

    header = ["Šifra opreme", "Naziv", "Delovi"]
    rows = [header, ["PART-XLSX", "Pumpa", "Мотор，Ventil、Zaptivka, Rotor"]]
    assert upload(rows, dry=True)["created"] == 1
    assert upload(rows)["created"] == 1
    assert upload([header, ["PART-XLSX", None, "Motor, Rotor"]])["unchanged"] == 1
    assert upload([header, ["PART-XLSX", None, "Senzor"]])["updated"] == 1
    for lang, label in [("zh", "部件"), ("sr", "Delovi"), ("en", "Parts")]:
        result = client.get("/api/equipment/export/xlsx", headers=admin_h, params={"lang": lang})
        exported = list(load_workbook(io.BytesIO(result.content)).active.values)
        assert exported[0][-1] == label
        assert next(r[-1] for r in exported if r[0] == "PART-XLSX") == "Motor, Ventil, Zaptivka, Rotor, Senzor"


@pytest.mark.parametrize(("part_id", "category", "fault", "expected"), [
    (1, "electrical", True, (1, "electrical")),
    (2, "electrical", True, (None, "electrical")),
    (True, "hydraulic", True, (None, "hydraulic")),
    ("1", ["electrical"], True, (None, None)),
    (1, "invalid", True, (1, None)),
    (1, "electrical", False, (1, None)),
])
def test_classification_parse(part_id, category, fault, expected):
    device = {"id": 7, "parts": [{"id": 1, "names": {"en": "Motor"}}]}
    if fault:
        device["fault_categories"] = ["electrical", "hydraulic"]
    classify = {"devices": [device]}
    base = {"source_lang": "en", "zh": "电机", "sr": "Мотор", "en": "Motor"}
    answer = {"part_id": part_id, "fault_category": category}
    result = translator.parse_result(json.dumps(base | {"devices": [{"id": 7} | answer]}), "Motor", classify)
    assert result.devices[7] == expected
    assert result.sr == "Motor"
    # 只问一台时模型把答案放在顶层也认
    assert translator.parse_result(json.dumps(base | answer), "Motor", classify).devices[7] == expected


def test_classification_parse_several_devices():
    classify = {"devices": [{"id": 1, "parts": [{"id": 10, "names": {}}], "fault_categories": ["electrical"]},
                            {"id": 2, "parts": [{"id": 20, "names": {}}]}]}
    response = {"source_lang": "en", "zh": "x", "sr": "x", "en": "x", "devices": [
        {"id": 1, "part_id": 20, "fault_category": "electrical"},  # 别的设备的部件不认
        {"id": 2, "part_id": 20, "fault_category": "electrical"},  # 这台没给类别
        {"id": 3, "part_id": 10}, "junk"]}
    result = translator.parse_result(json.dumps(response), "x", classify)
    assert result.devices == {1: (None, "electrical"), 2: (20, None)}
    flat = {"source_lang": "en", "zh": "x", "sr": "x", "en": "x", "part_id": 10}
    assert translator.parse_result(json.dumps(flat), "x", classify).devices == {}  # 问了多台，顶层答案不认


def test_task_classification_retry_edit_and_equipment_change(client, leader_h, fake):
    eid = eq(client, leader_h, "PART-AI", "球磨机")
    motor = part(client, leader_h, eid, {"zh": "电机"})["id"]
    other = eq(client, leader_h, "PART-AI-OTHER", "泵")
    fake.classification = {"part_id": motor, "fault_category": "electrical"}
    fake.mode = "400"
    tk = new_task(client, leader_h, equipment_id=eid, kind="fault")
    tid = tk["id"]
    assert (tk["equipment_part_id"], tk["fault_category"], tk["classify_source"]) == (None, None, None)
    fake.mode = "ok"
    fake.calls.clear()
    result = client.post(f"/api/tasks/{tid}/retranslate", headers=leader_h)
    assert result.status_code == 200, result.text
    tk = result.json()
    assert (tk["equipment_part_id"], tk["fault_category"], tk["classify_source"]) == (motor, "electrical", "ai")
    assert len(fake.calls) == 1
    envelope = json.loads(fake.calls[0]["messages"][-1]["content"])
    assert envelope["classify"]["devices"][0]["parts"][0]["id"] == motor

    fake.classification["fault_category"] = "mechanical"
    tk = edit(client, leader_h, tid, content="新的故障")
    assert tk["fault_category"] == "mechanical"
    tk = edit(client, leader_h, tid, equipment_id=other)
    assert tk["equipment_part_id"] is None
    tk = edit(client, leader_h, tid, content="检查泵")
    assert tk["classify_source"] == "ai" and tk["fault_category"] == "mechanical"
    assert client.patch(f"/api/tasks/{tid}", headers=leader_h, json={"equipment_part_id": motor}).status_code == 400
    tk = edit(client, leader_h, tid, equipment_id=eid, equipment_part_id=motor, fault_category=None)
    assert (tk["equipment_part_id"], tk["fault_category"], tk["classify_source"]) == (motor, None, "manual")
    tk = edit(client, leader_h, tid, content="重译，保留人工分类")
    assert (tk["equipment_part_id"], tk["fault_category"], tk["classify_source"]) == (motor, None, "manual")
    assert "classify" not in fake.calls[-1]["messages"][-1]["content"]
    tk = edit(client, leader_h, tid, equipment_id=other)  # 换了设备：新设备还没判断过，交给模型
    assert tk["equipment_part_id"] is None and tk["classify_source"] == "ai" and tk["fault_category"] == "mechanical"


def test_handover_and_breakdown_use_last_segment(client, admin_h, leader_h):
    eid = eq(client, admin_h, "PART-STATS", "水泵")
    motor = part(client, admin_h, eid, {"en": "Motor"})["id"]
    valve = part(client, admin_h, eid, {"en": "Valve"})["id"]
    task = new_task(client, leader_h, equipment_id=eid, kind="fault")
    task = edit(client, leader_h, task["id"], equipment_part_id=valve, fault_category="hydraulic")
    teams = {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}
    response = client.post("/api/handover", headers=leader_h, json={"task_ids": [task["id"]], "to_team_id": teams["T2"]})
    assert response.status_code == 200, response.text
    next_task = response.json()[0]
    assert (next_task["equipment_part_id"], next_task["fault_category"], next_task["classify_source"]) == (
        valve, "hydraulic", "manual")
    edit(client, admin_h, next_task["id"], equipment_part_id=motor, fault_category="electrical")
    for _ in range(2):
        task = new_task(client, leader_h, equipment_id=eid, kind="fault")
        edit(client, leader_h, task["id"], equipment_part_id=motor, fault_category="electrical")
    task = new_task(client, leader_h, equipment_id=eid, kind="maintenance")
    edit(client, leader_h, task["id"], equipment_part_id=motor)
    new_task(client, leader_h, equipment_id=eid, kind="fault")
    start = date.today() - timedelta(days=30)
    end = date.today() + timedelta(days=10)
    params = {"start": str(start), "end": str(end), "lang": "en"}
    result = client.get(f"/api/equipment-stats/{eid}/breakdown", headers=leader_h, params=params)
    assert result.status_code == 200, result.text
    data = result.json()
    rows = {r["part_id"]: r for r in data["parts"]}
    assert [rows[motor][k] for k in ("fault", "maintenance", "total", "open", "repeat")] == [3, 1, 4, 4, True]
    assert rows[valve]["total"] == 0 and rows[None]["fault"] == 1
    assert data["categories"]["electrical"] == 3 and data["categories"]["hydraulic"] == 0
    assert data["categories"]["unclassified"] == 1

    result = client.get("/api/equipment-stats/xlsx", headers=admin_h, params=params)
    detail = list(load_workbook(io.BytesIO(result.content))["Task chains"].values)
    assert detail[0][-3:] == ("Parts", "Fault category", "Check result")
    assert ("PART-STATS", next_task["id"], "Motor", "Electrical", None) in detail
    with SessionLocal() as db:
        rows = list(build_workbook(db, start, end, None, None, "en").active.values)
    assert rows[0][-2:] == ("Parts", "Fault category")
    assert next(row for row in rows if row[0] == next_task["id"])[-2:] == ("Motor", "Electrical")


def test_equipment_added_later_is_classified(client, leader_h, fake):
    """先录任务、后来才关联设备（内容没改、不用再翻译）：也会单独让模型判断一次部件；没部件的设备不调接口。"""
    eid = eq(client, leader_h, "PART-LATER", "振动筛")
    motor = part(client, leader_h, eid, {"zh": "振动电机"})["id"]
    bare = eq(client, leader_h, "PART-LATER-BARE", "皮带秤")
    fake.mode = "ok"
    tk = new_task(client, leader_h)
    assert tk["translation_status"] == "done" and tk["classify_source"] is None
    fake.classification = {"part_id": motor, "fault_category": None}
    fake.calls.clear()
    tk = edit(client, leader_h, tk["id"], equipment_id=eid)
    assert (tk["equipment_part_id"], tk["classify_source"]) == (motor, "ai")
    assert len(fake.calls) == 1 and json.loads(fake.calls[0]["messages"][-1]["content"])["classify"]
    fake.calls.clear()
    tk = edit(client, leader_h, tk["id"], equipment_id=bare)  # 没有部件、也不是故障维修：不调接口
    assert tk["equipment_part_id"] is None and tk["classify_source"] == "ai" and not fake.calls


def test_part_model_and_photo(client, admin_h, leader_h, fake):
    """部件：名称 - 型号规格 - 图片（用户 2026-12-15）。"""
    from PIL import Image

    src = eq(client, admin_h, "PART-PLC", "3#皮带 PLC柜")
    dst = eq(client, admin_h, "PART-PLC2", "4#皮带 PLC柜")
    base = f"/api/equipment/{src}/parts"
    r = client.post(base, headers=leader_h, json={"name": {"zh": "DI模块"}, "model": "  6ES7 321-1BL00-0AA0 "})
    assert r.status_code == 201, r.text
    di = next(p for p in r.json() if p["name"]["zh"] == "DI模块")
    assert di["model"] == "6ES7 321-1BL00-0AA0" and di["photo_url"] is None

    buf = io.BytesIO()
    Image.new("RGB", (3000, 2000), (200, 30, 30)).save(buf, "JPEG")
    r = client.post(f"{base}/{di['id']}/photo", headers=leader_h,
                    files={"file": ("di.jpg", buf.getvalue(), "image/jpeg")})
    assert r.status_code == 200, r.text
    url = next(p for p in r.json() if p["id"] == di["id"])["photo_url"]
    img = client.get(url)
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"
    assert max(Image.open(io.BytesIO(img.content)).size) == 1600  # 压到长边 1600，不裁剪
    assert client.get(url.split("&t=")[0] + "&t=bad").status_code == 404  # 没有签名看不了
    bad = client.post(f"{base}/{di['id']}/photo", headers=leader_h, files={"file": ("x.jpg", b"not an image", "image/jpeg")})
    assert bad.status_code == 400

    # 只改名称不动型号；送空字符串清空型号
    r = client.patch(f"{base}/{di['id']}", headers=leader_h, json={"name": {"zh": "DI 模块"}})
    assert next(p for p in r.json() if p["id"] == di["id"])["model"] == "6ES7 321-1BL00-0AA0"
    # 复制到另一个 PLC 柜：型号和图片一起带过去
    copied = client.post(f"/api/equipment/{dst}/parts/copy", headers=leader_h, json={"equipment_id": src}).json()
    assert copied[0]["model"] == "6ES7 321-1BL00-0AA0" and copied[0]["photo_url"]
    r = client.patch(f"{base}/{di['id']}", headers=leader_h, json={"model": ""})
    assert next(p for p in r.json() if p["id"] == di["id"])["model"] is None

    r = client.delete(f"{base}/{di['id']}/photo", headers=leader_h)
    assert next(p for p in r.json() if p["id"] == di["id"])["photo_url"] is None
    assert client.get(f"/api/equipment/{dst}/parts", headers=leader_h).json()[0]["photo_url"]  # 复制的那份还在
    # 没有设备管理权限的不能上传
    worker = client.post("/api/workers", headers=admin_h, json={"name": "Photo member", "team_id": 1}).json()
    account = client.put(f"/api/workers/{worker['id']}/account", headers=admin_h, json={"password": "1111"}).json()
    token = client.post("/api/auth/pin", json={"user_id": account["user_id"], "pin": "1111"}).json()["access_token"]
    member = {"Authorization": f"Bearer {token}"}
    client.post("/api/auth/change-password", headers=member, json={"old_password": "1111", "new_password": "2222"})
    denied = client.post(f"{base}/{di['id']}/photo", headers=member, files={"file": ("di.jpg", buf.getvalue(), "image/jpeg")})
    assert denied.status_code == 403
    assert client.patch(f"{base}/{di['id']}", headers=member, json={"model": "X"}).status_code == 403


def test_primary_equipment_owns_classification(client, admin_h, leader_h, fake):
    a = eq(client, admin_h, "PRIMARY-A", "一号设备")
    b = eq(client, admin_h, "PRIMARY-B", "二号设备")
    motor = part(client, leader_h, a, {"zh": "电机"})["id"]
    tid = new_task(client, leader_h, equipment_id=a, kind="fault")["id"]
    edit(client, leader_h, tid, equipment_part_id=motor, fault_category="electrical")
    linked = edit(client, leader_h, tid, equipment_ids=[a, b])
    assert (linked["equipment_part_id"], linked["fault_category"]) == (motor, "electrical")
    switched = edit(client, leader_h, tid, equipment_ids=[b, a])
    assert (switched["equipment_part_id"], switched["fault_category"]) == (None, None)
    invalid = client.patch(f"/api/tasks/{tid}", headers=leader_h, json={"equipment_part_id": motor})
    assert invalid.status_code == 400
