"""看板个数：只给能看运营总览的人；建一条任务后个数跟着变。"""

import uuid


def _totals(client, h):
    r = client.get("/api/dashboard", headers=h)
    assert r.status_code == 200, r.text
    return {k: sum(u[k] for u in r.json()["units"]) for k in r.json()["units"][0] if k != "id"}


def test_dashboard_requires_overview_permission(client, leader_h):
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/dashboard", headers=leader_h).status_code == 403


def test_dashboard_counts_open_tasks(client, admin_h, leader_h, rollback_case):
    before = _totals(client, admin_h)
    r = client.post("/api/tasks", headers=leader_h,
                    json={"client_id": str(uuid.uuid4()), "content": "看板计数", "source_lang": "zh", "lang": "zh"})
    assert r.status_code in (200, 201), r.text
    after = _totals(client, admin_h)
    assert after["not_started"] + after["in_progress"] == before["not_started"] + before["in_progress"] + 1
