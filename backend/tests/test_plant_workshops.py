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


def test_admin_edits_divisions_and_order(client, admin_h, leader_h, rollback_case):
    nav = client.get("/api/departments").json()
    assert [p["code"] for p in nav["plants"]] == ["mining", "concentrator", "market"]
    assert client.post("/api/plants", headers=leader_h, json={"name_zh": "动力厂"}).status_code == 403
    r = client.post("/api/plants", headers=admin_h, json={"name_zh": "动力厂", "name_sr": "Energana", "name_en": "Power"})
    assert r.status_code == 201, r.text
    new = r.json()
    shop = client.post("/api/workshops", headers=admin_h,
                       json={"name_zh": "锅炉", "name_sr": "Kotao", "name_en": "Boiler", "plant": new["code"]})
    assert shop.status_code == 201, shop.text
    assert client.delete(f"/api/plants/{new['id']}", headers=admin_h).status_code == 409
    concentrator = next(p for p in nav["plants"] if p["code"] == "concentrator")
    assert client.delete(f"/api/plants/{concentrator['id']}", headers=admin_h).status_code == 409

    ids = [new["id"], *[p["id"] for p in nav["plants"]]]
    assert client.put("/api/plants/order", headers=leader_h, json={"ids": ids}).status_code == 403
    assert client.put("/api/plants/order", headers=admin_h, json={"ids": ids}).status_code == 204
    assert [p["id"] for p in client.get("/api/departments").json()["plants"]] == ids

    other = client.post("/api/workshops", headers=admin_h,
                        json={"name_zh": "水泵", "name_sr": "Pumpe", "name_en": "Pumps", "plant": new["code"]}).json()
    swapped = [other["id"], shop.json()["id"]]
    assert client.put("/api/workshops/order", headers=admin_h, json={"ids": swapped}).status_code == 204
    shops = client.get("/api/departments").json()["workshops"]
    assert [w["id"] for w in shops if w["plant"] == new["code"]] == swapped
    for w in swapped:
        assert client.delete(f"/api/workshops/{w}", headers=admin_h).status_code == 204
    assert client.delete(f"/api/plants/{new['id']}", headers=admin_h).status_code == 204
