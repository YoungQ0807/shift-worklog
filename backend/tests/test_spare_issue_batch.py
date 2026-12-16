"""异常提醒：按类型筛选、各类型条数、批量处理（用户 2026-12-16）。"""
from uuid import uuid4

from .test_spares import BASE, api_part, spare_workshop  # noqa: F401
from .test_spare_issues import check, user_headers


def kinds(client, w, **params):
    response = client.get(BASE + "/issues/kinds", headers=w["h"], params=params)
    assert response.status_code == 200, response.text
    return {k["kind"]: k for k in response.json()}


def listed(client, w, **params):
    response = client.get(BASE + "/issues", headers=w["h"], params={"page_size": 200, **params})
    assert response.status_code == 200, response.text
    return response.json()


def test_kind_counts_filter_and_batch(client, spare_workshop, admin_h):
    w = spare_workshop
    tag = uuid4().hex[:8]
    # 三个备件找不到对应的设备部件（no_part），再记两条人工备注
    spares = [api_part(client, w, model=f"BATCH-{tag}-{i}", manufacturer="Maker") for i in range(3)]
    for i in range(2):
        assert client.post(BASE + "/issues", headers=w["h"], json={
            "client_id": str(uuid4()), "category": "stock", "problem": f"人工 {tag} {i}"}).status_code == 201
    check(client, w)

    k = kinds(client, w)
    assert k["check:part.no_part"]["count"] >= 3
    assert k["manual:stock"]["count"] >= 2
    # 搜索也作用在条数上
    assert kinds(client, w, q=f"人工 {tag}") == {"manual:stock": {"kind": "manual:stock", "origin": "manual",
                                                                   "category": "stock", "count": 2}}
    data = listed(client, w, kind="check:part.no_part")
    assert data["total"] == k["check:part.no_part"]["count"]
    assert all(r["raw"]["check_code"] == "no_part" for r in data["items"])
    manual = listed(client, w, kind="manual:stock", q=f"人工 {tag}")["items"]
    assert len(manual) == 2

    # 没有管理权限不能批量
    viewer = user_headers(client, w, admin_h)
    assert client.post(BASE + "/issues/batch", headers=viewer, json={
        "ids": [manual[0]["id"]], "action": "resolve"}).status_code == 403
    # 加备注必须写内容；ids 和 filter 必须给一个
    assert client.post(BASE + "/issues/batch", headers=w["h"], json={"ids": [manual[0]["id"]], "action": "note"}).status_code == 400
    assert client.post(BASE + "/issues/batch", headers=w["h"], json={"action": "resolve"}).status_code == 400

    # 勾选的两条：加备注（追加，不覆盖）
    assert client.patch(f"{BASE}/issues/{manual[0]['id']}", headers=w["h"], json={"note": "原备注"}).status_code == 200
    r = client.post(BASE + "/issues/batch", headers=w["h"], json={
        "ids": [m["id"] for m in manual], "action": "note", "note": "统一核对"}).json()
    assert r["changed"] == 2
    notes = {x["id"]: x["note"] for x in listed(client, w, kind="manual:stock", q=f"人工 {tag}")["items"]}
    assert notes[manual[0]["id"]] == "原备注\n统一核对" and notes[manual[1]["id"]] == "统一核对"

    # 按筛选全部标已处理，再全部重新打开
    flt = {"status": "open", "q": f"人工 {tag}", "kind": "manual:stock"}
    r = client.post(BASE + "/issues/batch", headers=w["h"], json={"filter": flt, "action": "resolve"}).json()
    assert r["changed"] == 2
    assert listed(client, w, **flt)["total"] == 0
    r = client.post(BASE + "/issues/batch", headers=w["h"], json={
        "filter": {**flt, "status": "resolved"}, "action": "reopen"}).json()
    assert r["changed"] == 2 and listed(client, w, **flt)["total"] == 2

    # 批量「取消关联并备注」：这几个备件记下原因，问题关掉，再自检也不报
    ours = [x for x in data["items"] if x["spare_id"] in {s["id"] for s in spares}]
    assert len(ours) == 3
    r = client.post(BASE + "/issues/batch", headers=w["h"], json={
        "ids": [x["id"] for x in ours] + [manual[0]["id"]], "action": "unlink", "note": "该设备已取消"}).json()
    assert r["changed"] == 3 and r["skipped"] == 1
    check(client, w)
    still = {x["spare_id"] for x in listed(client, w, kind="check:part.no_part")["items"]}
    assert not still & {s["id"] for s in spares}
    for s in spares:
        assert client.get(f"{BASE}/{s['id']}", headers=w["h"]).json()["no_part_note"] == "该设备已取消"
