"""固定按钮（运营总览、系统管理、MPP MES、全厂）的名称、隐藏、位置。"""
from .conftest import login


def test_fixed_buttons(client, admin_h, rollback_case):
    nav = client.get("/api/departments").json()["fixed"]
    assert set(nav) == {"overview", "ask", "admin", "mes", "whole"} and nav["mes"]["index"] is None
    leader = login(client, "t1_leader1", "t1_leader1")
    assert client.put("/api/nav-fixed", headers=leader, json={"mes": {"hidden": True}}).status_code == 403
    r = client.put("/api/nav-fixed", headers=admin_h, json={
        "mes": {"name_zh": "监控", "name_sr": "Nadzor", "name_en": "Monitor", "index": 9001, "hidden": True},
        "admin": {"hidden": True}, "nope": {"hidden": True}})
    assert r.status_code == 200, r.text
    nav = client.get("/api/departments").json()["fixed"]
    assert nav["mes"] == {"name_zh": "监控", "name_sr": "Nadzor", "name_en": "Monitor", "index": 9001, "hidden": True}
    assert nav["admin"]["hidden"] is False and "nope" not in nav  # 系统管理不能隐藏
    assert client.put("/api/nav-fixed", headers=admin_h, json={"mes": {"name_zh": "x" * 31}}).status_code == 422
