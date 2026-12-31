"""网络拓扑台账：权限、保存与冲突、历史版本、留痕、AI 查询（用户 2026-12-22）。数据是编的，真实台账不进仓库。"""

import copy
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import delete, select

from app import assistant, permissions, topology, topology_edit
from app.db import SessionLocal
from app.models import AuditLog, TopologyLedger, TopologyVersion, User

from .test_assistant import _member_h, _set_perm

COLS = ("设备名", "类型", "区域", "柜号", "端口配置")
DEVICES = [
    ("甲区/1#柜/1#交换机", "交换机", "一车间-甲区", "1#柜", "01–08口"),
    ("甲区/1#柜/1#FT", "光纤收发器", "一车间-甲区", "1#柜", "光口、电口1、电口2"),
    ("甲区/1#柜/1#OFD", "ODF", "一车间-甲区", "1#柜", "01–12口"),
    ("甲区/1#柜/11#OFD", "ODF", "一车间-甲区", "1#柜", "01–12口"),
    ("乙区/网络柜/2#OFD", "ODF", "一车间-乙区", "网络柜", "01–12口"),
    ("乙区/网络柜/3#FT", "光纤收发器", "一车间-乙区", "网络柜", "光口、电口1、电口2"),
    ("乙区/网络柜/1#PLC", "PLC", "一车间-乙区", "网络柜", "X1P1"),
]
LINKS = [
    ("T-001", "甲区/1#柜/1#交换机", "03口", "甲区/1#柜/1#FT", "电口1", "网线", "已核实"),
    ("T-002", "甲区/1#柜/1#FT", "光口", "甲区/1#柜/1#OFD", "05口", "光跳线", "已核实"),
    ("T-003", "甲区/1#柜/1#OFD", "05口", "乙区/网络柜/2#OFD", "07口", "室外光缆", "待核实"),
    ("T-004", "乙区/网络柜/2#OFD", "07口", "乙区/网络柜/3#FT", "光口", "光跳线", "已核实"),
    ("T-005", "乙区/网络柜/3#FT", "电口1", "乙区/网络柜/1#PLC", "X1P1", "网线", "已核实"),
]


def _data():
    return {
        "nid": 100,
        "saveHistory": [{"x": 1}],
        "sheets": {
            "devices": {"cols": list(COLS), "rows": [dict(zip(COLS, d), _id=f"d{i}") for i, d in enumerate(DEVICES)]},
            "links": {"cols": [], "rows": [dict(zip(("线缆编号", "A端设备", "A端端口", "B端设备", "B端端口", "线缆类型", "状态"), x),
                                                _id=f"l{i}") for i, x in enumerate(LINKS)]},
            "checks": {"cols": [], "rows": [{"_id": "c1", "序号": 1, "位置": "甲区/1#柜", "现场核对结果": ""}]},
            "routes": {"cols": [], "rows": [{"_id": "r1", "起点": "甲区/1#柜/1#OFD", "终点": "乙区/网络柜/2#OFD", "光缆 / 芯数": "12芯"}]},
        },
    }


@pytest.fixture
def ledger(client, admin_h):
    with SessionLocal() as db:
        db.execute(delete(TopologyVersion))
        db.execute(delete(TopologyLedger))
        db.commit()
    r = client.put("/api/topology", headers=admin_h, json={"base_version": 0, "data": _data(), "template": "QUJD"})
    assert r.status_code == 200, r.text
    return client.get("/api/topology", headers=admin_h).json()


def test_view_all_edit_only_when_granted(client, admin_h, leader_h, ledger):
    mh = _member_h(client, admin_h)
    for h in (leader_h, mh):
        got = client.get("/api/topology", headers=h).json()
        assert got["version"] == 1 and got["can_edit"] is False and "saveHistory" not in got["data"]
        assert client.put("/api/topology", headers=h, json={"base_version": 1, "data": _data()}).status_code == 403
    assert client.get("/api/topology/template", headers=leader_h).json() == {"template": "QUJD"}
    _set_perm(client, admin_h, "leader", "topology.edit", "all")
    try:
        assert client.get("/api/topology", headers=leader_h).json()["can_edit"] is True
        assert client.put("/api/topology", headers=leader_h, json={"base_version": 1, "data": _data()}).status_code == 200
    finally:
        _set_perm(client, admin_h, "leader", "topology.edit", "none")
    _set_perm(client, admin_h, "leader", "topology.view", "none")
    try:
        for path in ("", "/template", "/versions", "/versions/1"):
            assert client.get("/api/topology" + path, headers=leader_h).status_code == 403
    finally:
        _set_perm(client, admin_h, "leader", "topology.view", "all")
    assert client.get("/api/topology").status_code == 401


def test_save_conflict_versions_and_audit(client, admin_h, ledger, monkeypatch):
    data = copy.deepcopy(ledger["data"])
    data["sheets"]["links"]["rows"][2]["状态"] = "已核实"
    data["sheets"]["devices"]["rows"].append({"_id": "d99", "设备名": "甲区/1#柜/5#HUB", "类型": "光纤收发器"})
    gone = data["sheets"]["checks"]["rows"].pop()
    body = {"base_version": 1, "data": data}
    assert client.put("/api/topology", headers=admin_h, json=body).json()["version"] == 2
    assert client.put("/api/topology", headers=admin_h, json=body).status_code == 409  # 别人已经存了新版
    assert client.get("/api/topology/template", headers=admin_h).json() == {"template": "QUJD"}  # 没传模板就不动
    with SessionLocal() as db:
        logs = [a for a in db.scalars(select(AuditLog).where(AuditLog.entity == "topology").order_by(AuditLog.id.desc()).limit(3))]
    got = {(a.action, a.entity_id, a.field, a.new_value if a.field else None) for a in logs}
    assert got == {("update", "T-003", "状态", "已核实"), ("create", "甲区/1#柜/5#HUB", None, None), ("delete", "待核对清单 1", None, None)}
    assert json.loads(next(a for a in logs if a.action == "delete").old_value)["_id"] == gone["_id"]
    vs = client.get("/api/topology/versions", headers=admin_h).json()
    assert [v["version"] for v in vs] == [2, 1] and vs[0]["saved_by"]
    assert vs[0]["summary"]["sheets"] == {"devices": {"added": 1}, "links": {"changed": 1}, "checks": {"removed": 1}}
    assert len(client.get("/api/topology/versions/1", headers=admin_h).json()["data"]["sheets"]["devices"]["rows"]) == 7
    assert client.get("/api/topology/versions/77", headers=admin_h).status_code == 404
    # 历史只留最近几个；改得很多只记一条汇总
    monkeypatch.setattr("app.topology_store.KEEP", 2)
    monkeypatch.setattr("app.topology_store.AUDIT_ROWS", 3)
    assert client.put("/api/topology", headers=admin_h, json={"base_version": 2, "data": _data()}).status_code == 200
    assert [v["version"] for v in client.get("/api/topology/versions", headers=admin_h).json()] == [3, 2]


def test_rejects_bad_data(client, admin_h, ledger):
    for bad in ({}, {"sheets": {}}, {"sheets": {k: {"rows": [1]} for k in topology.SHEETS}}, {"sheets": None}):
        assert client.put("/api/topology", headers=admin_h, json={"base_version": 1, "data": bad}).status_code == 422
    assert client.get("/api/topology", headers=admin_h).json()["version"] == 1


def test_ports_and_trace():
    assert topology.port_config("表中记录 01–03口(上)；光口1–2、X1P1（3个）") == ["01口(上)", "02口(上)", "03口(上)", "光口1", "光口2", "X1P1"]
    assert topology.port_atoms("01/02口(光)") == ["01口(光)", "02口(光)"] and topology.port_atoms("未记录") == []
    net = topology.Network(_data())
    path = net.trace("甲区/1#柜/1#交换机", "03口")
    assert [[s["cable"] for s in p] for p in path] == [["T-001", "T-002", "T-003", "T-004", "T-005"]]
    assert path[0][-1]["device"] == "乙区/网络柜/1#PLC"
    assert net.find_port(net.dev("甲区/1#柜/1#交换机"), "3") == "03口"
    assert [d["设备名"] for d in net.find_devices("甲区1#柜1#ODF")] == ["甲区/1#柜/1#OFD"]  # 不会对上 11#OFD
    assert len(net.find_devices("switch")) == 1
    assert not [x for x in net.links if net.problem(x)]
    bad = _data()
    bad["sheets"]["links"]["rows"].append({"_id": "z", "线缆编号": "T-001", "A端设备": "甲区/1#柜/1#交换机", "A端端口": "03口",
                                           "B端设备": "没有", "B端端口": "1"})
    assert [topology.Network(bad).problem(x) for x in bad["sheets"]["links"]["rows"]][::5] == ["A端端口重复", "B端设备不在清单"]


@pytest.mark.parametrize("port", ["GE1/0/1", "1/0/1"])
def test_slash_interface_ports_ends_and_trace(port):
    data = _data()
    link = topology.rows(data, "links")[-1]
    link["B端端口"] = port
    name = link["B端设备"]
    net = topology.Network(data)
    assert net.ports(net.dev(name)) == ["X1P1", port]
    assert net.ends(name, port) == [(link, port, link["A端设备"], link["A端端口"])]
    assert net.trace(name, port)[0][0]["cable"] == "T-005"


def test_ai_tools(client, admin_h, ledger):
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.role == "admin"))
        ctx = assistant.Ctx(db=db, user=user, who=permissions.who(db, user), dept=None, lang="sr")
        run = lambda name, **a: json.loads(assistant.run_tool(ctx, name, json.dumps(a)))  # noqa: E731
        r = run("search_network", keyword="甲区 乙区")
        assert [x["cable"] for x in r["links"]] == ["T-003"] and r["fibre_routes_total"] == 1
        r = run("network_device", device="甲区 1#柜 1#交换机", port="3")
        assert r["port"] == "03口" and r["traced_paths"][0][-1]["device"] == "乙区/网络柜/1#PLC"
        r = run("network_device", device="乙区/网络柜/2#OFD")
        assert r["ports_used"] == 1 and "07口" not in r["ports_free"] and len(r["ports_free"]) == 11
        assert r["ports_with_room_for_one_more_link"] == []  # 07口 前后都接了
        r = run("network_device", device="乙区/网络柜/2#OFD", port="7")
        assert (r["links_on_port"], r["links_allowed_on_port"], r["can_add_link"]) == (2, 2, False)
        r = run("network_device", device="甲区/1#柜/1#交换机", port="3")
        assert (r["links_on_port"], r["links_allowed_on_port"], r["can_add_link"]) == (1, 1, False)
        assert len(run("network_device", device="OFD")["candidates"]) == 3
        assert run("search_network", keyword="不存在的")["areas"]
        r = run("network_overview")
        assert r["devices"] == 7 and r["links_to_verify_total"] == 1 and r["open_site_checks_total"] == 1
        assert ("topology", "甲区/1#柜/1#交换机") in ctx.sources
        ctx.who = permissions.Who(user=User(role="member"), perms={"topology.view": "none"}, worker_id=None, group=set())
        assert "permission" in run("network_overview")["note"]


def test_migration_defaults():
    for _, _, _, _, perms, _, _ in permissions.BUILTIN_ROLES:
        assert perms["topology.view"] == "all" and perms["topology.edit"] == "none"


def test_topology_is_not_factory_wide(client, admin_h):
    """拓扑权限和车间无关：不能让车间管理员管不了本车间的人；但能改拓扑的角色不能由车间管理员分配。"""
    perms = permissions.LEADER_PERMS | {"topology.edit": "all"}
    assert not permissions.factory_wide(perms)
    assert permissions.factory_wide(perms, {"topology.view"})
    assert permissions.factory_wide(perms | {"task.view": "all"})


# ---------------- AI 提出改动（用户 2026-12-22：AI 只提出，人确认才保存） ----------------
def _full():
    d = _data()
    d["options"] = {"设备类型": ["交换机", "ODF", "光纤收发器", "PLC"], "区域": ["一车间-甲区", "一车间-乙区"],
                    "线缆类型": ["网线", "光跳线", "室外光缆"], "状态": ["已核实", "待核实"], "去向状态": ["已记录", "待核实"],
                    "光缆层级": ["配线架级（已核实）", "配线架级（推断）"]}
    d["templates"] = [{"名称": "8口", "类型": "交换机", "端口配置": "01–08口"}]
    d["areaPrefix"] = {"一车间-甲区": "甲区"}
    return d


def _plan(*changes):
    return topology_edit.plan(_full(), list(changes), "2026-12-22")


def _add(**v):
    return {"action": "add", "item": "link", "values": v}


def test_ai_plan_link():
    data, items, errors = _plan(_add(a_device="甲区 1#柜 1#交换机", a_port="5", b_device="乙区/网络柜/3#FT", b_port="电口2", type="网线"))
    row = data["sheets"]["links"]["rows"][-1]
    assert not errors and items[0]["action"] == "create"
    assert (row["线缆编号"], row["A端端口"], row["B端端口"], row["状态"], row["_id"]) == ("T-006", "05口", "电口2", "待核实", "r101")
    # 改接：同一根线换口；原来的口空出来，可以在同一次里给别的线用
    _, items, errors = _plan({"action": "update", "item": "link", "target": "T-001", "values": {"a_port": "4"}},
                             _add(a_device="甲区/1#柜/1#交换机", a_port="3", b_device="乙区/网络柜/3#FT", b_port="电口2", type="网线"))
    assert not errors and items[0]["fields"] == [{"field": "A端端口", "old": "03口", "new": "04口"}]
    _, items, errors = _plan({"action": "delete", "item": "link", "target": "l0"})
    assert not errors and items[0]["name"] == "T-001" and items[0]["line"].startswith("甲区/1#柜/1#交换机 [03口]")


def test_ai_joins_two_odf_ports_that_have_patch_cords(client, admin_h, ledger):
    """用户 2026-12-26：两边 OFD 的口前面都有跳线，后面的光缆还能加，追线要能贯通。"""
    data = _data()
    data["sheets"]["links"]["rows"].pop(2)  # 去掉中间的光缆 T-003
    with SessionLocal() as db:
        db.scalar(select(TopologyLedger)).data = data
        db.commit()
        user = db.scalar(select(User).where(User.role == "admin"))
        ctx = assistant.Ctx(db=db, user=user, who=permissions.who(db, user), dept=None, lang="zh")
        r = json.loads(assistant.run_tool(ctx, "network_device", json.dumps({"device": "乙区/网络柜/2#OFD", "port": "7"})))
        assert (r["links_on_port"], r["can_add_link"]) == (1, True)
        r = json.loads(assistant.run_tool(ctx, "network_device", json.dumps({"device": "乙区/网络柜/2#OFD"})))
        assert r["ports_with_room_for_one_more_link"] == ["07口"] and "07口" not in r["ports_free"]
        db.rollback()
    new, _, errors = topology_edit.plan(data, [_add(a_device="甲区/1#柜/1#OFD", a_port="5", b_device="乙区/网络柜/2#OFD",
                                                    b_port="7", type="室外光缆")], "2026-12-26")
    assert not errors
    assert topology.Network(new).trace("甲区/1#柜/1#交换机", "03口")[0][-1]["device"] == "乙区/网络柜/1#PLC"


@pytest.mark.parametrize("change, why", [
    (_add(a_device="甲区/1#柜/1#交换机", a_port="3", b_device="乙区/网络柜/3#FT", b_port="电口2", type="网线"), "already used by T-001"),
    (_add(a_device="甲区/1#柜/1#OFD", a_port="5", b_device="乙区/网络柜/3#FT", b_port="电口2", type="光跳线"), "already used"),  # ODF 前后都占了
    (_add(a_device="甲区/1#柜/1#交换机", a_port="9", b_device="乙区/网络柜/3#FT", b_port="电口2", type="网线"), "has no port '9'"),
    (_add(a_device="OFD", a_port="1", b_device="乙区/网络柜/3#FT", b_port="电口2", type="网线"), "ambiguous"),
    (_add(a_device="没有这台", a_port="1", b_device="乙区/网络柜/3#FT", b_port="电口2", type="网线"), "not in the register"),
    (_add(a_device="甲区/1#柜/1#交换机", a_port="5", b_device="乙区/网络柜/3#FT", b_port="电口2", type="光纤线"), "use one of"),
    ({"action": "delete", "item": "device", "target": "甲区/1#柜/1#FT"}, "by hand"),
    ({"action": "update", "item": "device", "target": "甲区/1#柜/1#FT", "values": {"name": "x"}}, "by hand"),
    ({"action": "update", "item": "link", "target": "T-404", "values": {"note": "x"}}, "not found"),
    ({"action": "update", "item": "link", "target": "T-001", "values": {"status": "已核实"}}, "nothing to change"),
    ({"action": "update", "item": "link", "target": "T-001", "values": {"_id": "x"}}, "unknown fields"),
    ({"action": "add", "item": "device", "values": {"name": "甲区/1#柜/2#交换机", "type": "交换机", "area": "一车间-甲区", "ports": "01–07口"}}, "match a template"),
    ("x", "must be an object"),
])
def test_ai_plan_refuses(change, why):
    _, _, errors = _plan(change)
    assert len(errors) == 1 and why in errors[0], errors


def test_find_routes_by_endpoint_area():
    data = _data()
    route = topology.rows(data, "routes")[0]
    route["起点"] += " 下块"
    net = topology.Network(data)
    assert net.find_routes("一车间-甲区") == [route]
    assert net.find_routes("一车间-乙区") == [route]
    assert not net.find_routes("一车间-丙区")


def test_device_routes_match_full_name(monkeypatch):
    data = _data()
    topology.rows(data, "devices").extend([{"设备名": "P1"}, {"设备名": "P10"}])
    topology.rows(data, "routes").extend([
        {"_id": "a", "起点": "P1", "终点": "外站"},
        {"_id": "b", "起点": "外站", "终点": "p1 下块"},
        {"_id": "c", "起点": "P10", "终点": "P10 下块"},
    ])
    monkeypatch.setattr(assistant, "_network", lambda ctx: topology.Network(data))
    result = assistant.tool_network_device(SimpleNamespace(sources={}), "P1")
    assert [r["id"] for r in result["fibre_routes"]] == ["a", "b"]


@pytest.mark.parametrize("action", ["add", "update"])
@pytest.mark.parametrize("end,area", [
    ("甲区/1#柜/11#OFD", "一车间-甲区"),
    ("一车间-甲区", "一车间-甲区"),
    ("一车间-甲区外站", ""),
])
def test_route_area_and_review(action, end, area):
    data = _full()
    field = "终点对应本表区域"
    topology.rows(data, "routes")[0][field] = "一车间-乙区"
    change = {"action": action, "item": "route", "values": {"to": end}}
    if action == "add":
        change["values"]["from"] = "乙区/网络柜/2#OFD"
    else:
        change["target"] = "r1"
    result, items, errors = topology_edit.plan(data, [change], "2026-12-22")
    assert not errors, errors
    assert topology.rows(result, "routes")[-1].get(field, "") == area
    old = "" if action == "add" else "一车间-乙区"
    changes = [f for f in items[0]["fields"] if f["field"] == field]
    assert changes == ([{"field": field, "old": old, "new": area}] if old != area else [])


@pytest.mark.parametrize("repeat_end", [False, True])
def test_route_preserves_manual_area_when_end_unchanged(repeat_end):
    data = _full()
    row = topology.rows(data, "routes")[0]
    row["终点对应本表区域"] = "手填区域"
    values = {"note": "新说明"}
    if repeat_end:
        values["to"] = row["终点"]
    change = {"action": "update", "item": "route", "target": "r1", "values": values}
    result, items, errors = topology_edit.plan(data, [change], "2026-12-22")
    assert not errors, errors
    assert topology.rows(result, "routes")[0]["终点对应本表区域"] == "手填区域"
    assert items[0]["fields"] == [{"field": "说明", "old": "", "new": "新说明"}]


def test_ai_plan_device_route_check():
    data, items, errors = _plan(
        {"action": "add", "item": "device", "values": {"name": "甲区/1#柜/2#交换机", "type": "交换机", "area": "一车间-甲区",
                                                       "cabinet": "1#柜", "ports": "1-8口"}},
        _add(a_device="甲区/1#柜/2#交换机", a_port="1", b_device="甲区/1#柜/1#交换机", b_port="8", type="网线"),  # 接到刚加的设备
        {"action": "update", "item": "device", "target": "甲区/1#柜/1#FT", "values": {"note": "新标签"}},
        {"action": "add", "item": "route", "values": {"from": "甲区/1#柜/11#OFD", "to": "水泵房", "status": "已记录"}},
        {"action": "update", "item": "check", "target": "c1", "values": {"result": "已看过"}})
    assert not errors, errors
    assert [i["action"] for i in items] == ["create", "create", "update", "create", "update"]
    assert data["sheets"]["devices"]["rows"][-1]["端口配置"] == "01–08口"
    assert items[3]["warn"] == "place" and data["sheets"]["routes"]["rows"][-1]["层级"] == "配线架级（已核实）"
    assert data["sheets"]["checks"]["rows"][0]["核对日期"] == "2026-12-22"


def _ask(client, h, monkeypatch, changes):
    """假的 AI：先调「提出改动」，再回答。"""
    msgs = iter([{"tool_calls": [{"id": "1", "function": {"name": "propose_network_changes", "arguments": json.dumps({"changes": changes})}}]},
                 {"content": "请核对"}])
    seen = []
    monkeypatch.setattr(assistant.llm_config, "current", lambda: assistant.llm_config.LLMConfig("deepseek", "https://example.com", "k", "m", "m"))
    monkeypatch.setattr(assistant, "_post", lambda c, cfg, body, **_: seen.append(body) or {"choices": [{"message": next(msgs)}]})
    r = client.post("/api/assistant/ask", headers=h, json={"question": "改一下", "lang": "zh"})
    assert r.status_code == 200, r.text
    return r.json(), json.loads(seen[-1]["messages"][-1]["content"])


def test_ai_change_needs_confirmation(client, admin_h, leader_h, ledger, monkeypatch):
    assert client.put("/api/topology", headers=admin_h, json={"base_version": 1, "data": _full()}).status_code == 200
    change = [{"action": "update", "item": "link", "target": "T-001", "values": {"a_port": "6"}}]
    port = lambda: client.get("/api/topology", headers=admin_h).json()["data"]["sheets"]["links"]["rows"][0]["A端端口"]  # noqa: E731
    # 只能看的人：AI 也提不出改动
    r, told = _ask(client, leader_h, monkeypatch, change)
    assert r["proposal"] is None and "only view" in told["note"]
    # 取消
    r, _ = _ask(client, admin_h, monkeypatch, change)
    assert r["proposal"]["status"] == "pending" and "ops" not in r["proposal"] and port() == "03口"  # 还没保存
    url = f"/api/assistant/{r['id']}/proposal"
    assert client.post(url, headers=leader_h, json={"accept": True}).status_code == 404  # 别人不能替他确认
    assert client.post(url, headers=admin_h, json={"accept": False}).json()["status"] == "cancelled"
    assert client.post(url, headers=admin_h, json={"accept": True}).status_code == 409 and port() == "03口"
    # 确认
    r, _ = _ask(client, admin_h, monkeypatch, change)
    url = f"/api/assistant/{r['id']}/proposal"
    got = client.post(url, headers=admin_h, json={"accept": True}).json()
    assert got["status"] == "applied" and got["version"] == 3 and port() == "06口"
    assert client.post(url, headers=admin_h, json={"accept": True}).status_code == 409  # 连点两下
    v = client.get("/api/topology/versions", headers=admin_h).json()[0]
    assert v["version"] == 3 and v["summary"]["ai_question"] == r["id"]
    with SessionLocal() as db:
        a = db.scalar(select(AuditLog).where(AuditLog.entity == "topology").order_by(AuditLog.id.desc()))
        assert (a.entity_id, a.new_value, a.extra["ai_question"]) == ("T-001", "06口", r["id"])
    h = next(q for q in client.get("/api/assistant/history", headers=admin_h).json() if q["id"] == r["id"])
    assert h["proposal"]["status"] == "applied"
    # 提出以后别人改了同一处：不保存
    r, _ = _ask(client, admin_h, monkeypatch, [{"action": "update", "item": "link", "target": "T-001", "values": {"a_port": "7"}}])
    assert client.put("/api/topology", headers=admin_h, json={"base_version": 3, "data": _full()}).status_code == 200
    assert client.post(f"/api/assistant/{r['id']}/proposal", headers=admin_h, json={"accept": True}).status_code == 409
    assert port() == "03口"


def test_find_device_after_cabinet_ending_in_digit():
    d = _data()
    d["sheets"]["devices"]["rows"].append({"_id": "z", "设备名": "甲区/CC401/1#HUB", "类型": "交换机"})
    assert [x["设备名"] for x in topology.Network(d).find_devices("cc401 1#hub")] == ["甲区/CC401/1#HUB"]


def _ip(i, ip, **kw):
    return {"_id": f"i{i}", "IP 地址": ip, **kw}


def test_ip_table_is_optional_logged_and_searchable(client, admin_h, ledger):
    """IP 地址表是后来加的：没有它的台账照样能存；加了以后留痕、AI 能查。"""
    assert "ips" not in ledger["data"]["sheets"]
    data = _data()
    data["sheets"]["ips"] = {"cols": [], "rows": [
        _ip(1, "192.0.2.5", **{"对应设备": "甲区/1#柜/1#交换机", "用途 / 名称": "管理口", "状态": "在用"}),
        _ip(2, "192.0.2.50", **{"用途 / 名称": "备用电脑", "状态": "空闲"}), _ip(3, "198.51.100.5")]}
    assert client.put("/api/topology", headers=admin_h, json={"base_version": 1, "data": data}).status_code == 200
    with SessionLocal() as db:
        logs = db.scalars(select(AuditLog).where(AuditLog.entity == "topology").order_by(AuditLog.id.desc()).limit(3)).all()
        assert {"192.0.2.5", "192.0.2.50", "198.51.100.5"} == {x.entity_id for x in logs}
    net = topology.Network(data)
    assert [r["_id"] for r in net.find_ips("192.0.2.5")] == ["i1"]
    assert [r["_id"] for r in net.find_ips("192.0.2")] == [r["_id"] for r in net.find_ips("192.0.2.x")] == ["i1", "i2"]
    assert [r["_id"] for r in net.find_ips("备用电脑")] == ["i2"]
    assert topology.valid(_data()) and not topology.valid({"sheets": data["sheets"] | {"ips": {}}})
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == "admin"))
        ctx = assistant.Ctx(db=db, user=user, who=permissions.who(db, user), dept=None, lang="zh")
        got = assistant.tool_search_network(ctx, "192.0.2.5")
        assert got["ip_addresses"] == [{"ip": "192.0.2.5", "device": "甲区/1#柜/1#交换机", "purpose": "管理口", "status": "在用"}]
        assert assistant.tool_network_device(ctx, "甲区/1#柜/1#交换机")["ip_addresses"][0]["ip"] == "192.0.2.5"
        assert assistant.tool_network_overview(ctx)["ip_addresses"] == 3
    # 存上来的台账没有这张表：不报错，也不能把现有的 IP 清掉
    assert client.put("/api/topology", headers=admin_h, json={"base_version": 2, "data": _data()}).status_code == 200
    kept = client.get("/api/topology", headers=admin_h).json()["data"]["sheets"]["ips"]["rows"]
    assert [r["_id"] for r in kept] == ["i1", "i2", "i3"]


def test_paired_port_occupancy():
    """01/02口 占 01口 和 02口：和单独登记的 01口 算重复；名字里本来就有斜杠的端口不拆（用户 2026-12-26）。"""
    data = _data()
    row = lambda i, a, pa, b, pb: {"_id": i, "线缆编号": i, "A端设备": a, "A端端口": pa, "B端设备": b, "B端端口": pb, "线缆类型": "网线", "状态": "已核实"}
    sw, odf, plc = "甲区/1#柜/1#交换机", "甲区/1#柜/11#OFD", "乙区/网络柜/1#PLC"
    a, b = row("P1", sw, "01/02口", odf, "01/02口"), row("P2", odf, "03口", sw, "02口")
    g1, g2 = row("G1", plc, "GE1/0/1", odf, "05口"), row("G2", plc, "GE1/0/2", odf, "06口")
    data["sheets"]["links"]["rows"] += [a, b, g1, g2]
    net = topology.Network(data)
    assert net.problem(a) == "A端端口重复" and net.problem(b) == "B端端口重复"
    assert net.problem(g1) == net.problem(g2) == ""
    b["B端端口"] = "04口"
    assert topology.Network(data).problem(a) == ""


@pytest.mark.parametrize("a,pa,b,pb,cabinet,expected", [
    (2, "01/02口", 3, "01/02口", "1#柜", "光跳线（接头未记录）"),
    (2, "01口", 3, "01口", "2#柜", "光缆（柜间）"),
    (4, "01口", 3, "01口", "", "室外光缆"),
    (2, "01口", 3, "01口", "", "光纤（类型未记录）"),
    (0, "01口", 5, "电口2", "", "网线（类别未记录）"),
])
def test_auto_cable(a, pa, b, pb, cabinet, expected):
    data = _full()
    topology.rows(data, "devices")[3]["柜号"] = cabinet
    data["options"]["线缆类型"] += list(topology_edit.CABLE_DEFAULT.values())
    change = _add(a_device=DEVICES[a][0], a_port=pa, b_device=DEVICES[b][0], b_port=pb)
    result, _, errors = topology_edit.plan(data, [change], "2026-12-26")
    assert not errors
    assert topology.rows(result, "links")[-1]["线缆类型"] == expected


def test_auto_cable_conflict_and_explicit_type():
    change = _add(a_device=DEVICES[0][0], a_port="01口", b_device=DEVICES[3][0], b_port="01口")
    _, _, errors = _plan(change)
    assert "conflict" in errors[0] and "ask the user" in errors[0]
    change["values"]["type"] = "光跳线"
    result, _, errors = _plan(change)
    assert not errors and topology.rows(result, "links")[-1]["线缆类型"] == "光跳线"


def test_auto_cable_move_and_keep():
    data = _full()
    data["options"]["线缆类型"].append("光跳线 LC-LC")
    topology.rows(data, "links")[1]["线缆类型"] = "光跳线 LC-LC"
    move = {"action": "update", "item": "link", "target": "T-002", "values": {"b_port": "06口"}}
    data, _, errors = topology_edit.plan(data, [move], "2026-12-26")
    assert not errors and topology.rows(data, "links")[1]["线缆类型"] == "光跳线 LC-LC"
    move["values"] = {"b_device": DEVICES[4][0]}
    data, _, errors = topology_edit.plan(data, [move], "2026-12-26")
    assert not errors and topology.rows(data, "links")[1]["线缆类型"] == "室外光缆"
    topology.rows(data, "links")[1]["线缆类型"] = "光跳线"
    move["values"] = {"note": "待查", "b_port": "6"}
    data, _, errors = topology_edit.plan(data, [move], "2026-12-26")
    assert not errors and topology.rows(data, "links")[1]["线缆类型"] == "光跳线"


def test_auto_cable_existing_and_options():
    data = _full()
    data["options"]["线缆类型"] = ["Cat 6", "网线（类别未记录）", "网线", "光跳线"]
    change = _add(a_device=DEVICES[1][0], a_port="电口2", b_device=DEVICES[0][0], b_port="01口")
    result, _, errors = topology_edit.plan(data, [change], "2026-12-26")
    assert not errors and topology.rows(result, "links")[-1]["线缆类型"] == "网线"  # 反向沿用 T-001
    change["values"]["a_device"] = DEVICES[5][0]
    data["options"]["线缆类型"].remove("网线（类别未记录）")
    result, _, errors = topology_edit.plan(data, [change], "2026-12-26")
    assert not errors and topology.rows(result, "links")[-1]["线缆类型"] == "Cat 6"
    data["options"]["线缆类型"] = ["光跳线"]
    _, _, errors = topology_edit.plan(data, [change], "2026-12-26")
    assert "ask the user" in errors[0]


def test_ai_slash_port_occupancy():
    data = _full()
    topology.rows(data, "devices")[6]["端口配置"] += "；GE1/0/1、GE1/0/2"
    changes = [_add(a_device=DEVICES[6][0], a_port=f"GE1/0/{i}", b_device=DEVICES[0][0], b_port=str(i))
               for i in (1, 2)]
    _, _, errors = topology_edit.plan(data, changes, "2026-12-26")
    assert not errors
    changes[1]["values"]["a_port"] = "GE1/0/1"
    _, _, errors = topology_edit.plan(data, changes, "2026-12-26")
    assert "already used" in errors[0]


@pytest.fixture(autouse=True)
def _external_qa(monkeypatch):
    """这里测的是问答本身：当作系统管理员已打开「发给外部服务」（开关本身在 test_outbound.py 测）。"""
    from app import outbound

    monkeypatch.setattr(outbound, "external_qa_allowed", lambda db: True)
