"""任务历史和出勤格子详情都遵守任务可见性规则。"""

from uuid import uuid4

import pytest

from .conftest import login
from .test_roles import pin_login


@pytest.fixture(scope="module")
def visibility_data(client, admin_h):
    teams = {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}

    def worker(name, team_id):
        response = client.post("/api/workers", headers=admin_h, json={"name": name, "team_id": team_id})
        assert response.status_code == 201, response.text
        return response.json()["id"]

    member_id = worker("Visibility Member", teams["T1"])
    other_worker_id = worker("Visibility Worker", teams["T2"])
    account = client.put(f"/api/workers/{member_id}/account", headers=admin_h, json={"password": "1234"})
    assert account.status_code == 200, account.text
    user_id = account.json()["user_id"]
    initial = pin_login(client, user_id, "1234")
    assert initial.status_code == 200 and initial.json()["user"]["must_change_password"]
    initial_headers = {"Authorization": f"Bearer {initial.json()['access_token']}"}
    changed = client.post("/api/auth/change-password", headers=initial_headers,
                          json={"old_password": "1234", "new_password": "8765"})
    assert changed.status_code == 204, changed.text
    session = pin_login(client, user_id, "8765")
    assert session.status_code == 200, session.text
    assert session.json()["user"]["role_info"]["code"] == "member"
    member_headers = {"Authorization": f"Bearer {session.json()['access_token']}"}

    def task(team_id, worker_id, content):
        response = client.post("/api/tasks", headers=admin_h, json={
            "client_id": str(uuid4()), "team_id": team_id, "worker_ids": [worker_id],
            "content": content, "lang": "en",
        })
        assert response.status_code == 201, response.text
        return response.json()

    marker = "T2-VISIBILITY-REGRESSION-CONTENT"
    other_task = task(teams["T2"], other_worker_id, marker)
    edited = client.patch(f"/api/tasks/{other_task['id']}", headers=admin_h,
                          json={"content": f"{marker}-edited", "lang": "en"})
    assert edited.status_code == 200, edited.text
    own_task = task(teams["T1"], member_id, "Visible team task")
    return member_headers, own_task, other_task, other_worker_id, marker


def test_task_history_visibility(client, admin_h, visibility_data):
    member_headers, own_task, other_task, _, marker = visibility_data
    task_url = f"/api/tasks/{other_task['id']}"
    assert client.get(task_url, headers=member_headers).status_code == 403
    denied = client.get(f"{task_url}/history", headers=member_headers)
    assert denied.status_code == 403
    assert denied.json()["detail"] == "not your team's task"

    history = client.get(f"{task_url}/history", headers=admin_h)
    assert history.status_code == 200
    assert any(marker in (record["old_value"] or "") and f"{marker}-edited" in (record["new_value"] or "")
               for record in history.json())
    assert client.get(f"/api/tasks/{own_task['id']}/history", headers=member_headers).status_code == 200
    team2_headers = login(client, "t2_leader1", "t2_leader1")
    assert client.get(f"{task_url}/history", headers=team2_headers).status_code == 200


def test_person_day_task_visibility(client, admin_h, visibility_data):
    member_headers, _, other_task, worker_id, marker = visibility_data
    url = f"/api/workers/{worker_id}/day"
    params = {"day": other_task["shift_date"]}
    member_day = client.get(url, headers=member_headers, params=params)
    assert member_day.status_code == 200
    assert member_day.json()["attendance"]
    assert all(task["id"] != other_task["id"] for task in member_day.json()["tasks"])
    assert marker not in member_day.text

    admin_day = client.get(url, headers=admin_h, params=params)
    assert admin_day.status_code == 200
    assert admin_day.json()["attendance"] == member_day.json()["attendance"]
    assert any(task["id"] == other_task["id"] for task in admin_day.json()["tasks"])
    assert marker in admin_day.text


def test_create_without_edit_role(client, admin_h):
    """自定义角色「能新建任务、不能修改」：能建，但改不了任何任务（包括自己建的）。
    内置角色里新建和修改总是一起给，以前没有测试能区分这两个权限（把修改的检查换成新建，测试照样全过）。"""
    import uuid

    from app.db import SessionLocal
    from app.models import User

    teams = {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}
    role = client.post("/api/roles", headers=admin_h, json={
        "name_zh": "只建不改", "login_mode": "password",
        "permissions": {"task.view": "team", "task.create": "team", "task.edit": "none"}}).json()
    w = client.post("/api/workers", headers=admin_h, json={"name": "Create Only", "team_id": teams["T1"]}).json()
    client.patch(f"/api/workers/{w['id']}", headers=admin_h, json={"role_id": role["id"]})
    acc = client.put(f"/api/workers/{w['id']}/account", headers=admin_h,
                     json={"username": "createonly", "password": "pass1234"}).json()
    with SessionLocal() as db:
        db.get(User, acc["user_id"]).must_change_password = False
        db.commit()
    tok = client.post("/api/auth/login", data={"username": "createonly", "password": "pass1234"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}

    mine = client.post("/api/tasks", headers=h, json={"client_id": str(uuid.uuid4()), "content": "只建不改", "lang": "zh"})
    assert mine.status_code == 201, mine.text
    other = client.post("/api/tasks", headers=admin_h, json={
        "client_id": str(uuid.uuid4()), "content": "别人的任务", "lang": "zh", "team_id": teams["T1"]}).json()
    for t in (mine.json(), other):
        got = client.get(f"/api/tasks/{t['id']}", headers=h).json()
        assert got["perms"]["edit"] is False and got["can_edit"] is False
        assert client.patch(f"/api/tasks/{t['id']}", headers=h, json={"content": "改了"}).status_code == 403
