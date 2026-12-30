"""设备变量：校验、导入按位号对上、变量名登记翻译。位号都是虚构的。"""
from app.wincc import screens, texts


def _data(**var):
    return {"items": [{"id": "d1", "type": "pump", "vars": [{"id": "v1", **var}], "card": {"dx": 0, "dy": 100}}], "pipes": []}


def test_import_maps_variable_points_and_waits_for_missing_ones():
    data = _data(point=1)
    counts = screens.resolve(data, {("A", "DEMO_I"): 77}, {"1": ["A", "DEMO_I"]})
    assert data["items"][0]["vars"][0] == {"id": "v1", "point": 77}
    assert counts["bound"] == 1

    data = _data(point=1)
    counts = screens.resolve(data, {}, {"1": ["A", "DEMO_P"]})
    assert data["items"][0]["vars"][0] == {"id": "v1", "wait": ["A", "DEMO_P"]}
    assert counts["waiting"] == [("A", "DEMO_P")] and screens.waiting(data)

    screens.resolve(data, {("A", "DEMO_P"): 5})
    assert data["items"][0]["vars"][0] == {"id": "v1", "point": 5} and not screens.waiting(data)


def test_variable_names_are_collected_for_translation():
    class Screen:
        name_zh = name_sr = name_en = ""
        data = _data(label_zh="电机电流")

    assert "电机电流" in texts.collect(Screen())


def test_save_keeps_variables_and_rejects_bad_ones(client, admin_h):
    def body(**var):
        return dict(name_zh="变量画面", name_sr="", name_en="", data={"w": 1500, "h": 800, **_data(**var)})

    url = "/api/wincc/screens"
    assert client.post(url, json=body(point="1"), headers=admin_h).status_code == 422
    assert client.post(url, json=body(unit="x" * 21), headers=admin_h).status_code == 422
    assert client.post(url, json=body(show=1), headers=admin_h).status_code == 422
    r = client.post(url, json=body(label_zh="功率", show=True, unit="kW"), headers=admin_h)
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    try:
        saved = next(s for s in client.get(url, headers=admin_h).json() if s["id"] == sid)
        assert saved["data"]["items"][0]["vars"] == [{"id": "v1", "label_zh": "功率", "show": True, "unit": "kW"}]
    finally:
        client.delete(f"{url}/{sid}", headers=admin_h)
