"""车间（workshops）：导航用的一层。只有系统管理员能改，下面还有单位时不能删。"""


def test_workshop_crud_and_assignment(client, admin_h, leader_h, rollback_case):
    body = {"name_zh": "脱水车间", "name_sr": "Pogon", "name_en": "Workshop", "plant": "concentrator"}
    assert client.post("/api/workshops", json=body, headers=leader_h).status_code == 403
    shop = client.post("/api/workshops", json=body, headers=admin_h).json()
    dept = client.get("/api/departments").json()["departments"][0]
    put = {k: dept[k] for k in ("name_zh", "name_sr", "name_en", "is_active")}

    assert client.put(f"/api/departments/{dept['id']}", json={**put, "workshop_id": 999}, headers=admin_h).status_code == 400
    assert client.put(f"/api/departments/{dept['id']}", json={**put, "workshop_id": shop["id"]}, headers=admin_h).status_code == 200
    # 不传 workshop_id 不改归属
    assert client.put(f"/api/departments/{dept['id']}", json=put, headers=admin_h).json()["workshop_id"] == shop["id"]
    assert client.delete(f"/api/workshops/{shop['id']}", headers=admin_h).status_code == 409

    client.put(f"/api/departments/{dept['id']}", json={**put, "workshop_id": None}, headers=admin_h)
    renamed = client.put(f"/api/workshops/{shop['id']}", json={**body, "name_zh": "脱水"}, headers=admin_h).json()
    assert renamed["name_zh"] == "脱水"
    assert [w["id"] for w in client.get("/api/departments").json()["workshops"]] == [shop["id"]]
    assert client.delete(f"/api/workshops/{shop['id']}", headers=admin_h).status_code == 204
