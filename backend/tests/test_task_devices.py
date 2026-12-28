"""任务的每台设备各自记检查结果、部件、故障类别（task_equipment，迁移 0045，用户 2026-12-21）。"""

import json
import uuid
from datetime import date, timedelta

from app import audit
from app.db import SessionLocal
from app.routers.export import build_workbook

from .test_equipment_parts import part
from .test_equipment_stats import eq
from .test_translation import fake, new_task  # noqa: F401

START = date.today() - timedelta(days=3)
END = date.today() + timedelta(days=3)


def create(client, h, devices, kind="inspection", **kw):
    r = client.post("/api/tasks", headers=h, json={"client_id": str(uuid.uuid4()), "content": "巡检三台泵", "lang": "zh",
                                                   "kind": kind, "devices": devices} | kw)
    assert r.status_code == 201, r.text
    return r.json()


def by_eq(task):
    return {d["equipment"]["id"]: d for d in task["devices"]}


def test_each_device_has_its_own_result(client, admin_h, leader_h):
    a, b, c = (eq(client, admin_h, f"DEV-{x}", f"泵{x}") for x in "ABC")
    seal = part(client, admin_h, b, {"zh": "机封"})["id"]
    motor = part(client, admin_h, a, {"zh": "电机"})["id"]
    t = create(client, leader_h, [
        {"equipment_id": a, "result": "normal"},
        {"equipment_id": b, "result": "pending", "part_id": seal, "fault_category": "mechanical"},
        {"equipment_id": c},
    ])
    assert t["equipment_ids"] == [a, b, c] and t["equipment"]["id"] == a
    d = by_eq(t)
    assert (d[a]["result"], d[a]["part_id"], d[a]["fault_category"]) == ("normal", None, None)
    assert (d[b]["result"], d[b]["part_id"], d[b]["fault_category"], d[b]["classify_source"]) == (
        "pending", seal, "mechanical", "manual")
    assert d[b]["part"]["zh"] == "机封" and d[c]["result"] is None
    tid = t["id"]

    def patch(**data):
        return client.patch(f"/api/tasks/{tid}", headers=leader_h, json=data)

    # 巡查里「正常」的设备不能填故障类别；别的设备的部件不行
    assert patch(devices=[{"equipment_id": a, "fault_category": "electrical"}, {"equipment_id": b}, {"equipment_id": c}]).status_code == 400
    assert patch(devices=[{"equipment_id": a, "part_id": seal}, {"equipment_id": b}, {"equipment_id": c}]).status_code == 400
    # 只改传了的字段；去掉一台、换顺序，留下的设备保留各自的结果
    r = patch(devices=[{"equipment_id": c, "result": "fixed", "fault_category": "electrical"}, {"equipment_id": b}])
    assert r.status_code == 200, r.text
    d = by_eq(r.json())
    assert r.json()["equipment_ids"] == [c, b] and r.json()["equipment"]["id"] == c
    assert (d[b]["result"], d[b]["part_id"], d[b]["fault_category"]) == ("pending", seal, "mechanical")
    assert (d[c]["result"], d[c]["fault_category"]) == ("fixed", "electrical")
    # 结果改回正常：故障类别清掉（巡查任务），部件留着
    d = by_eq(patch(devices=[{"equipment_id": c}, {"equipment_id": b, "result": "normal"}]).json())
    assert (d[b]["result"], d[b]["part_id"], d[b]["fault_category"]) == ("normal", seal, None)
    # 旧客户端：顶层 equipment_part_id 算第一台的；devices 和 equipment_ids 对不上 → 400
    assert patch(equipment_part_id=motor).status_code == 400
    assert patch(devices=[{"equipment_id": a}], equipment_ids=[b]).status_code == 400
    d = by_eq(patch(equipment_ids=[a, c, b]).json())
    assert d[c]["result"] == "fixed" and d[a]["result"] is None
    t = patch(equipment_part_id=motor).json()
    assert by_eq(t)[a]["part_id"] == motor and t["equipment_part_id"] == motor

    # 留痕
    hist = client.get(f"/api/tasks/{tid}/history", headers=leader_h).json()
    assert any(h["field"] == "devices" for h in hist)
    # 操作记录页：留痕里只有 id，编号和部件名随页带回（部件名按界面语言，没有译文用原文）
    page = client.get("/api/audit", headers=admin_h, params={"entity": "task", "entity_id": str(tid), "lang": "sr"}).json()
    assert page["equipment_codes"] == {str(a): "DEV-A", str(b): "DEV-B", str(c): "DEV-C"}
    assert page["part_names"] == {str(seal): "机封", str(motor): "电机"}


def test_device_history_and_audit(client, admin_h, leader_h):
    a, b, c = (eq(client, admin_h, f"HIST-{x}", f"泵{x}") for x in "ABC")
    motor = part(client, admin_h, a, {"zh": "电机", "sr": "Motor"})["id"]
    # 名称要独有：别的测试翻过同样的文字，译文表里就有译文，会直接带出来
    seal = part(client, admin_h, c, {"en": "Seal HIST"})["id"]
    t = create(client, leader_h, [{"equipment_id": a, "part_id": motor}, {"equipment_id": b}])
    url = f"/api/tasks/{t['id']}"
    r = client.patch(url, headers=leader_h, json={"devices": [{"equipment_id": c, "part_id": seal}]})
    assert r.status_code == 200, r.text

    def history(**params):
        rows = client.get(f"{url}/history", headers=leader_h, params=params).json()
        return {h["field"]: h for h in rows}

    # 换掉两台：设备列表含全部三台，单值只记新旧第一台
    codes = {str(a): "HIST-A", str(b): "HIST-B", str(c): "HIST-C"}
    rows = history()
    assert rows["devices"]["equipment_codes"] == rows["equipment_ids"]["equipment_codes"] == codes
    assert rows["equipment_id"]["equipment_codes"] == {str(a): "HIST-A", str(c): "HIST-C"}
    assert rows["equipment_ids"]["part_names"] == rows["equipment_id"]["part_names"] == {}
    assert rows[None]["equipment_codes"] == rows[None]["part_names"] == {}
    assert rows["devices"]["part_names"] == {str(motor): "电机", str(seal): "Seal HIST"}
    params = {"entity": "task", "entity_id": t["id"], "lang": "sr"}
    page = client.get("/api/audit", headers=admin_h, params=params).json()
    assert page["equipment_codes"] == codes
    assert page["part_names"] == history(lang="sr")["devices"]["part_names"] == {str(motor): "Motor", str(seal): "Seal HIST"}
    assert client.get(f"{url}/history?lang=de", headers=leader_h).status_code == 422

    # 部件删掉后，旧记录还在，只返回查得到的名称
    assert client.delete(f"/api/equipment/{a}/parts/{motor}", headers=admin_h).status_code == 204
    page = client.get("/api/audit", headers=admin_h, params=params).json()
    assert page["part_names"] == history()["devices"]["part_names"] == {str(seal): "Seal HIST"}


def test_legacy_device_audit(client, admin_h, leader_h):
    a, b, c = (eq(client, admin_h, f"OLD-{x}", f"泵{x}") for x in "ABC")
    tid = create(client, leader_h, [])["id"]
    with SessionLocal() as db:
        for field, old, new in [
            ("devices", "{", [None, {"equipment_id": [], "part_id": {}}, {"equipment_id": a}]),
            ("equipment_ids", "null", [b, {}, True, 10**30]),
            ("equipment_id", str(c), "bad"),
        ]:
            for entity in ("project", "task"):
                audit.log(db, user_id=None, action="update", entity=entity, entity_id=tid,
                          field=field, old=old, new=new)
        db.commit()
    rows = client.get(f"/api/tasks/{tid}/history", headers=leader_h).json()
    assert [r["equipment_codes"] for r in rows[-3:]] == [{str(a): "OLD-A"}, {str(b): "OLD-B"}, {str(c): "OLD-C"}]
    params = {"entity": "project", "entity_id": tid, "limit": 3}
    page = client.get("/api/audit", headers=admin_h, params=params).json()
    assert page["equipment_codes"] == {str(a): "OLD-A", str(b): "OLD-B", str(c): "OLD-C"}
    assert page["part_names"] == {}


def test_detail_endpoint_and_handover(client, admin_h, leader_h):
    a, b = (eq(client, admin_h, f"DEVD-{x}", f"筛{x}") for x in "AB")
    t = create(client, leader_h, [{"equipment_id": a}, {"equipment_id": b}], kind="maintenance")
    url = f"/api/tasks/{t['id']}/devices"
    assert client.put(url, headers=leader_h, json={"devices": [{"equipment_id": 999999, "result": "normal"}]}).status_code == 400
    r = client.put(url, headers=leader_h, json={"devices": [{"equipment_id": b, "result": "pending", "fault_category": "hydraulic"}]})
    assert r.status_code == 200, r.text
    d = by_eq(r.json())
    assert d[a]["result"] is None and (d[b]["result"], d[b]["fault_category"]) == ("pending", "hydraulic")
    # 移交：每台设备的结果一起带到下一段
    teams = {x["code"]: x["id"] for x in client.get("/api/teams", headers=admin_h).json()}
    new = client.post("/api/handover", headers=leader_h, json={"task_ids": [t["id"]], "to_team_id": teams["T2"]}).json()[0]
    assert (by_eq(new)[b]["result"], by_eq(new)[b]["fault_category"]) == ("pending", "hydraulic")
    # 已移交的一段不能再填
    assert client.put(url, headers=leader_h, json={"devices": [{"equipment_id": a, "result": "normal"}]}).status_code == 403


def test_statistics_count_faults_per_device(client, admin_h, leader_h):
    a, b, c = (eq(client, admin_h, f"DEVS-{x}", f"皮带{x}") for x in "ABC")
    belt = part(client, admin_h, b, {"zh": "托辊"})["id"]

    def stats():
        data = client.get("/api/equipment-stats", headers=admin_h, params={"start": START, "end": END}).json()
        return data, {r["equipment"]["id"]: r for r in data["items"]}

    before, _ = stats()
    # 巡查三台：只有 b 查出问题待处理 → 只有 b 记一次故障
    create(client, leader_h, [{"equipment_id": a, "result": "normal"},
                              {"equipment_id": b, "result": "pending", "part_id": belt, "fault_category": "mechanical"},
                              {"equipment_id": c, "result": "normal"}])
    # 故障维修两台：a 标了正常不算故障，c 没填算
    create(client, leader_h, [{"equipment_id": a, "result": "normal"}, {"equipment_id": c}], kind="fault")
    data, rows = stats()
    assert (rows[a]["faults"], rows[b]["faults"], rows[c]["faults"]) == (0, 1, 1)
    assert (rows[a]["pending"], rows[b]["pending"], rows[c]["pending"]) == (0, 1, 0)
    assert rows[a]["inspection"] == rows[a]["fault"] == 1  # 类型次数照旧
    assert data["unique_faults"] == before["unique_faults"] + 2
    params = {"start": START, "end": END}
    br = client.get(f"/api/equipment-stats/{b}/breakdown", headers=admin_h, params=params).json()
    assert next(p for p in br["parts"] if p["part_id"] == belt)["fault"] == 1 and br["categories"]["mechanical"] == 1
    tl = client.get(f"/api/equipment-stats/{b}/timeline", headers=admin_h, params=params).json()
    assert (tl[0]["result"], tl[0]["part"]["zh"], tl[0]["fault_category"], tl[0]["fault"]) == ("pending", "托辊", "mechanical", True)
    tl = client.get(f"/api/equipment-stats/{a}/timeline", headers=admin_h, params=params).json()
    assert all(x["result"] == "normal" and not x["fault"] for x in tl)
    # 导出：「设备检查」表每台一行
    with SessionLocal() as db:
        book = build_workbook(db, START, END, None, None, "zh")
    rows_x = list(book["设备检查"].values)
    assert rows_x[0][4:] == ("设备", "检查结果", "部件", "故障类别")
    assert any(r[4].startswith("DEVS-B") and r[5:] == ("问题待处理", "托辊", "机械") for r in rows_x[1:])


def test_ai_classifies_every_device(client, admin_h, leader_h, fake):
    a, b = (eq(client, admin_h, f"DEVAI-{x}", f"磨{x}") for x in "AB")
    pa = part(client, admin_h, a, {"zh": "衬板"})["id"]
    pb = part(client, admin_h, b, {"zh": "齿轮"})["id"]
    fake.mode = "ok"
    fake.classification = {"devices": [{"id": a, "part_id": pa, "fault_category": None},
                                       {"id": b, "part_id": pb, "fault_category": "mechanical"}]}
    fake.calls.clear()
    t = new_task(client, leader_h, kind="inspection",
                 devices=[{"equipment_id": a, "result": "normal"}, {"equipment_id": b, "result": "pending"}])
    assert len(fake.calls) == 1  # 两台设备一次调用
    envelope = json.loads(fake.calls[0]["messages"][-1]["content"])
    offered = {d["id"]: d for d in envelope["classify"]["devices"]}
    assert "fault_categories" not in offered[a] and "fault_categories" in offered[b]  # 只有查出问题的给类别
    d = by_eq(t)
    assert (d[a]["part_id"], d[a]["fault_category"], d[a]["classify_source"]) == (pa, None, "ai")
    assert (d[b]["part_id"], d[b]["fault_category"], d[b]["classify_source"]) == (pb, "mechanical", "ai")
    # 人工改了 b：再改内容只重猜 a
    client.patch(f"/api/tasks/{t['id']}", headers=leader_h, json={"devices": [{"equipment_id": a}, {"equipment_id": b, "part_id": None}]})
    fake.calls.clear()
    fake.classification = {"devices": [{"id": a, "part_id": None}, {"id": b, "part_id": pb}]}
    t = client.patch(f"/api/tasks/{t['id']}", headers=leader_h, json={"content": "巡检两台磨机，B 齿轮异响"}).json()
    t = client.get(f"/api/tasks/{t['id']}", headers=leader_h).json()
    envelope = json.loads(fake.calls[0]["messages"][-1]["content"])
    assert [x["id"] for x in envelope["classify"]["devices"]] == [a]
    d = by_eq(t)
    assert (d[a]["part_id"], d[a]["classify_source"]) == (None, "ai")
    assert (d[b]["part_id"], d[b]["classify_source"]) == (None, "manual")


def test_department_default_fault_category(client, admin_h, leader_h):
    """车间的默认故障类别（迁移 0046，用户 2026-12-21）：只存设置，预先选上由前端做；不传不改，传 null 清空。"""
    dept = client.get("/api/departments").json()["departments"][0]
    url = f"/api/departments/{dept['id']}"
    names = {k: dept[k] for k in ("name_zh", "name_sr", "name_en")}
    assert client.put(url, headers=leader_h, json=names | {"default_fault_category": "electrical"}).status_code == 403
    assert client.put(url, headers=admin_h, json=names | {"default_fault_category": "nonsense"}).status_code == 422
    r = client.put(url, headers=admin_h, json=names | {"default_fault_category": "electrical"})
    assert r.status_code == 200 and r.json()["default_fault_category"] == "electrical"
    assert client.put(url, headers=admin_h, json=names).json()["default_fault_category"] == "electrical"  # 不传不改
    listed = next(d for d in client.get("/api/departments").json()["departments"] if d["id"] == dept["id"])
    assert listed["default_fault_category"] == "electrical"
    # 后台不自动补：没填的设备照旧没有类别
    a = eq(client, admin_h, "DEVDEF-A", "默认类别")
    t = create(client, leader_h, [{"equipment_id": a, "result": "pending"}])
    assert t["devices"][0]["fault_category"] is None
    assert client.put(url, headers=admin_h, json=names | {"default_fault_category": None}).json()["default_fault_category"] is None
