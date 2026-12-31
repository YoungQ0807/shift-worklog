import json

import pytest
from sqlalchemy import event, select

from app import audit, models as m
from app.db import SessionLocal, engine
from .test_equipment_parts import part
from .test_equipment_stats import eq
from .test_translation import fake, new_task  # noqa: F401


def detail(client, headers, *ids, lang="zh"):
    r = client.get("/api/audit/detail", params={"ids": ",".join(map(str, ids)), "lang": lang}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_parts(client, admin_h, leader_h, fake):
    eid = eq(client, admin_h, "EQ-77", "测试泵")
    pid = part(client, admin_h, eid, {"zh": "轴承"})["id"]
    path = f"/api/equipment/{eid}/parts/{pid}"
    assert client.patch(path, headers=admin_h, json={"quantity": 3}).is_success
    url = f"/api/audit?entity=equipment_part&entity_id={pid}"
    items = client.get(url, headers=admin_h).json()["items"]
    assert items[0]["label"] == "EQ-77 · 轴承"
    assert "extra" not in items[0]
    ids = [r["id"] for r in items]
    data = detail(client, admin_h, *reversed(ids))
    assert [r["id"] for r in data["items"]] == ids
    assert {"create", "update"} <= {r["action"] for r in data["items"]}
    assert data["target"]["kind"] == "equipment_part"
    assert (data["target"]["id"], data["target"]["equipment_id"]) == (pid, eid)
    assert data["names"]["equipment"][str(eid)] == "EQ-77 测试泵"
    assert client.get(f"/api/audit/detail?ids={ids[0]}", headers=leader_h).status_code == 403
    assert client.delete(path, headers=admin_h).is_success
    deleted = client.get(url, headers=admin_h).json()["items"][0]
    assert deleted["action"] == "delete" and deleted["label"] == "轴承"
    assert detail(client, admin_h, deleted["id"])["target"] is None


def record(db, entity, key, **kwargs):
    audit.log(db, user_id=None, entity=entity, entity_id=key, action=kwargs.pop("action", "update"), **kwargs)
    db.flush()
    return db.scalar(select(m.AuditLog.id).order_by(m.AuditLog.id.desc()).limit(1))


def test_spares(client, admin_h):
    with SessionLocal.begin() as db:
        uid = db.scalar(select(m.User.id).where(m.User.role == "admin"))
        dep = m.Department(plant_id=db.scalar(select(m.Plant.id)), code="TEST", name_zh="测试单位",
                           name_sr="Test", name_en="Test unit")
        db.add(dep)
        db.flush()
        did = dep.id
        old, new = [m.SparePart(code=c, name_zh="密封", department_id=did, created_by=uid, updated_by=uid)
                    for c in ("S1", "S2")]
        db.add_all([old, new])
        db.flush()
        sid = new.id
        db.add(m.SpareMerge(source_id=old.id, target_id=sid, source_code=old.code, merged_by=uid))
        issue = m.SpareIssue(department_id=did, source_key="check", problem="重复备件", spare_id=old.id,
                             created_by=uid, updated_by=uid)
        db.add(issue)
        db.flush()
        a = record(db, "spare_issue", issue.id)
        b = record(db, "spare_part", old.id, new={"name_zh": "密封", "links": [{"spare_id": sid}]},
                   extra={"department_id": did, "count": 2})
        c = record(db, "spare_issue", f"department:{did}", action="self_check")
    data = detail(client, admin_h, a)
    assert data["items"][0]["label"] == "重复备件"
    assert data["target"] == dict(kind="spare", id=sid, department_id=did, department="测试单位", equipment_id=None)
    data = detail(client, admin_h, b, lang="en")
    assert data["target"]["id"] == sid and data["target"]["department"] == "Test unit"
    assert data["names"]["spare"][str(sid)] == "S2 密封"
    assert data["names"]["department"][str(did)] == "Test unit"
    assert data["items"][0]["extra"]["count"] == 2
    assert detail(client, admin_h, c)["target"] is None


def test_sensitive_and_invalid_keys(client, admin_h):
    with SessionLocal.begin() as db:
        a = record(db, "setting", "default_password", old="PRIVATE", new="PRIVATE")
        b = record(db, "equipment", "2147483648", old={"name_en": "Old", "password": "PRIVATE"},
                   new={"rows": [{"secret": "PRIVATE", "url": "https://PRIVATE", "answer": "PRIVATE"}]},
                   extra={"webhook": "PRIVATE", "token": "PRIVATE", "other": "PRIVATE", "count": 1})
        c = record(db, "exam_question", 1, action="export", extra={"answer": "PRIVATE"})
        d = record(db, "spare_import", "ff2a-a111")
    data = detail(client, admin_h, a, b, c, d)
    assert "PRIVATE" not in json.dumps(data)
    assert data["target"] is None
    assert [r["label"] for r in data["items"]] == [None, None, "Old", None]
    assert data["items"][-1]["old_value"] is None
    assert data["items"][-2]["extra"] == {"count": 1}
    assert "PRIVATE" in client.get("/api/audit?entity=setting", headers=admin_h).text


@pytest.mark.parametrize("ids", ["", "1,,2", "a", "-1", "0", "2147483648", "1," * 200 + "1"])
def test_bad_ids(client, admin_h, ids):
    assert client.get("/api/audit/detail", params={"ids": ids}, headers=admin_h).status_code in (400, 422)


def test_task_links_and_nested_references(client, admin_h, leader_h, fake):
    eid = eq(client, admin_h, "EQ-78", "测试电机")
    pid = part(client, admin_h, eid, {"zh": "转子"})["id"]
    tid = new_task(client, leader_h, content="检查转子", equipment_id=eid)["id"]
    with SessionLocal.begin() as db:
        t = db.get(m.Task, tid)
        worker = db.scalar(select(m.Worker))
        plant = db.scalar(select(m.Plant))
        wid, name = worker.id, worker.name
        code, plant_name = plant.code, plant.name_zh
        log = m.TaskLog(task_id=tid, source_lang="zh", shift_date=t.shift_date, shift_kind=t.shift_kind,
                        created_by=t.created_by, recorded_at=m.utcnow())
        plan = m.WorkPlan(department_id=t.team.department_id, mode="normal")
        card = m.ExperienceCard(task_id=tid, last_task_id=tid, equipment_id=eid)
        snap = m.FaultSnapshot(root_task_id=tid, equipment_id=eid, fault_source="manual", fault_at=m.utcnow(), points=[])
        db.add_all([log, plan, card, snap])
        db.flush()
        t.work_plan_id = plan.id
        cases = [(record(db, key, row.id), text) for key, row, text in (
            ("task_log", log, "检查转子"), ("work_plan", plan, "检查转子"),
            ("fault_snapshot", snap, "EQ-78"), ("experience_card", card, "EQ-78"))]
        rid = record(db, "task", tid, old={"links": [{"equipment_id": eid, "part_id": pid}]},
                     new={"plant": code, "task_root_id": tid}, extra={"internal": {"workers": [wid]}})
    for key, text in cases:
        data = detail(client, admin_h, key)
        assert data["items"][0]["label"] == text
        assert data["target"]["kind"] == "task" and data["target"]["id"] == tid
    data = detail(client, admin_h, rid)
    assert data["items"][0]["extra"] is None
    assert data["names"]["worker"][str(wid)] == name
    assert data["names"]["plant"][code] == plant_name
    assert data["names"]["task"][str(tid)] == "检查转子"
    assert data["equipment_codes"][str(eid)] == "EQ-78"
    assert data["part_names"][str(pid)] == "转子"


def test_redact_urls_and_keep_change_status(client, admin_h):
    flags = {"url_changed": False, "secret_changed": True}
    statuses = {**flags, "api_key": "changed", "secret": "unchanged", "url": "cleared"}
    with SessionLocal.begin() as db:
        a = record(db, "feedback", 1, field="content", old="看 https://PRIVATE/a?token=PRIVATE，已处理。",
                   new="见（HTTP://PRIVATE）和 ftp://PRIVATE/file.txt. Done")
        b = record(db, "setting", 2, old={"rows": [statuses]}, extra=flags,
                   new={"note": "检查 wss://PRIVATE 后重试", "token": "PRIVATE", "secret": 1})
        c = record(db, "setting", 3, field="api_key", old="PRIVATE", new="changed",
                   extra={"secret_changed": "PRIVATE"})
        d = record(db, "setting", 4, field="url_changed", old=False, new=True)
    data = detail(client, admin_h, a, b, c, d)
    assert "PRIVATE" not in json.dumps(data)
    flag, field, nested, content = data["items"]
    assert (flag["old_value"], flag["new_value"]) == ("false", "true")
    assert content["old_value"] == "看 …，已处理。"
    assert content["new_value"] == "见（…）和 …. Done"
    assert json.loads(nested["old_value"]) == {"rows": [statuses]}
    assert json.loads(nested["new_value"]) == {"note": "检查 … 后重试", "token": None, "secret": None}
    assert nested["extra"] == flags
    assert field["old_value"] is None and field["new_value"] == "changed"


def test_list_names_batched(client, admin_h):
    with SessionLocal.begin() as db:
        roles = db.scalars(select(m.Role).limit(2)).all()
        dept = db.scalar(select(m.Department))
        worker = db.scalar(select(m.Worker))
        user = db.scalar(select(m.User))
        expected = {"role": {str(r.id): r.name_en for r in roles}, "department": {str(dept.id): dept.name_en},
                    "worker": {str(worker.id): worker.name}, "user": {str(user.id): user.full_name}}
        ids = [record(db, "setting", "batch", field="role_id", new=roles[i % 2].id,
                      old={"department_id": dept.id, "resolved_by": user.id}, extra={"worker_id": worker.id})
               for i in range(20)]

    def page(limit):
        queries = []

        def count(conn, cursor, statement, *args):
            queries.append(statement)

        event.listen(engine, "before_cursor_execute", count)
        try:
            response = client.get(f"/api/audit?entity=setting&entity_id=batch&lang=en&limit={limit}", headers=admin_h)
        finally:
            event.remove(engine, "before_cursor_execute", count)
        assert response.status_code == 200, response.text
        assert len(response.json()["items"]) == limit
        return response.json()["names"], len(queries)

    _, single = page(1)
    names, multiple = page(len(ids))
    assert multiple == single
    assert names == detail(client, admin_h, *ids, lang="en")["names"]
    for kind, values in expected.items():
        assert names[kind] == values
