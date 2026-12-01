"""任务转成项目（用户 2026-12-01）：这条任务（连同移交链）成为新项目的第一个子项目。"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from .conftest import login


@pytest.fixture(scope="module")
def teams(client, admin_h):
    return {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}


def make(client, h, teams, **kw):
    body = {"client_id": str(uuid.uuid4()), "content": "更换 5# 皮带机全部托辊", "lang": "zh", "team_id": teams["T1"]} | kw
    r = client.post("/api/tasks", headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def convert(client, h, tid, **body):
    return client.post(f"/api/projects/from-task/{tid}", headers=h, json=body)


def test_convert_basic(client, admin_h, teams):
    t = make(client, admin_h, teams)
    assert t["perms"]["project"] is True
    r = convert(client, admin_h, t["id"])
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["name"]["zh"] == "更换 5# 皮带机全部托辊" and p["team_id"] == teams["T1"] and p["transferable"] is True
    assert [s["id"] for s in p["subs"]] == [t["id"]] and p["total"] == 1 and p["done"] == 0
    got = client.get(f"/api/tasks/{t['id']}", headers=admin_h).json()
    assert got["project"]["id"] == p["id"] and got["perms"]["project"] is False
    hist = client.get(f"/api/tasks/{t['id']}/history", headers=admin_h).json()
    assert any(h["action"] == "to_project" and h["field"] == "project_id" for h in hist)
    # 已经是项目的子项目：不能再转
    assert convert(client, admin_h, t["id"]).status_code == 409
    # 之后照常在项目里加子项目；全部做完项目才完成
    r = client.post(f"/api/projects/{p['id']}/subs", headers=admin_h,
                    json={"lang": "zh", "subs": [{"content": "调皮带跑偏", "team_id": teams["T1"]}]})
    assert r.status_code == 200 and r.json()["total"] == 2


def test_convert_name_lang_and_not_transferable(client, admin_h, teams):
    t = make(client, admin_h, teams, transferable=False)
    r = convert(client, admin_h, t["id"], name="Remont trake 5", lang="sr")
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["name"]["sr"] == "Remont trake 5" and p["source_lang"] == "sr" and p["transferable"] is False
    assert convert(client, admin_h, make(client, admin_h, teams)["id"], name="x" * 201).status_code == 422


def test_convert_whole_chain(client, admin_h, teams):
    now = datetime.now(timezone.utc).replace(microsecond=0)
    t = make(client, admin_h, teams, status="in_progress", start_at=(now - timedelta(hours=3)).isoformat())
    new = client.post("/api/handover", headers=admin_h, json={"task_ids": [t["id"]], "to_team_id": teams["T2"]}).json()[0]
    old = client.get(f"/api/tasks/{t['id']}", headers=admin_h).json()
    assert old["perms"]["project"] is False  # 已移交的段不能转
    assert convert(client, admin_h, t["id"]).status_code == 409
    r = convert(client, admin_h, new["id"])
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    assert r.json()["total"] == 1  # 已移交的段不算子项目个数
    for tid in (t["id"], new["id"]):  # 整条链都挂到项目上
        assert client.get(f"/api/tasks/{tid}", headers=admin_h).json()["project"]["id"] == pid
    # 接着移交：新的一段也在项目里
    nxt = client.post("/api/handover", headers=admin_h, json={"task_ids": [new["id"]], "to_team_id": teams["T3"]}).json()[0]
    assert nxt["project"]["id"] == pid


def test_cannot_convert(client, admin_h, teams):
    done = make(client, admin_h, teams, status="done")
    assert done["perms"]["project"] is False and convert(client, admin_h, done["id"]).status_code == 409
    gone = make(client, admin_h, teams)
    client.post(f"/api/tasks/{gone['id']}/discard", headers=admin_h, json={"reason": "重复"})
    assert convert(client, admin_h, gone["id"]).status_code == 409
    # 预订（还没开工、有计划时间）不能转
    booked = make(client, admin_h, teams, planned_at=(datetime.now(timezone.utc) + timedelta(days=2)).isoformat())
    assert booked["perms"]["project"] is False and convert(client, admin_h, booked["id"]).status_code == 409
    assert convert(client, admin_h, 99999999).status_code == 404


def test_convert_permissions(client, admin_h, leader_h, teams):
    t = make(client, admin_h, teams)
    t2_h = login(client, "t2_leader1", "t2_leader1")
    got = client.get(f"/api/tasks/{t['id']}", headers=t2_h).json()
    if got.get("perms", {}).get("edit"):
        pytest.skip("2 班班长此刻和 1 班合并显示，能改 1 班的任务")
    assert got["perms"]["project"] is False
    assert convert(client, t2_h, t["id"]).status_code == 403
    # 1 班班长：能改本班组任务、能给本班组建项目
    mine = client.get(f"/api/tasks/{t['id']}", headers=leader_h).json()
    assert mine["perms"]["project"] is True
    assert convert(client, leader_h, t["id"]).status_code == 201
