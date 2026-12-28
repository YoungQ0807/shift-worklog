"""监控视频拓扑图：权限、保存与冲突、历史版本合并、留痕、照片、译文、导出再导入（用户 2026-12-22）。数据是编的，真实台账不进仓库。"""

import copy
import io
from datetime import timedelta

import pytest
from PIL import Image
from sqlalchemy import delete, select

from app import camera_topology as ct
from app import translation_service, translator
from app.db import SessionLocal
from app.models import AuditLog, CameraPhoto, CameraText, CameraTopology, CameraTopologyVersion

from .test_assistant import _member_h, _set_perm

URL = "/api/camera-topology"
P1 = "p-11111111-2222-3333-4444-555555555555"
NODES = [
    {"id": "D01", "parent": None, "code": "D01", "ip": "", "name": "甲区机柜", "en": "Cabinet A", "sr": "Orman A", "area": "甲区", "areaEn": "Area A",
     "areaSr": "Zona A", "photoRefs": ["D01", P1], "swLoc": "二楼"},
    {"id": "D02", "parent": "D01", "code": "D02", "ip": "192.0.2.2", "name": "乙区交换机", "en": "", "below": "D01",
     "noteText": {"values": ["钥匙在值班室", "", ""], "review": {"source": 0}}},
    {"id": "c1", "parent": "D02", "ip": "192.0.2.10", "name": "MPP-1# Traka-1#皮带", "en": "", "sr": "", "chNo": 5, "srv": "192.0.2.250", "camType": "IPC",
     "camModel": "M1", "xlHold": [{"srv": "192.0.2.251"}]},
    {"id": "c2", "parent": None, "pool": True, "ip": "192.0.2.11", "name": "未安装", "en": "", "sr": ""},
    {"id": "s1", "parent": None, "areaSlot": True, "ip": "", "name": "丙区", "en": "", "area": "丙区", "areaEn": "", "areaSr": ""},
]


def _jpeg(color="red", size=(640, 480)):
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, "JPEG")
    return b.getvalue()


def _upload(client, h, pid, raw=None):
    return client.put(f"{URL}/photos/{pid}", headers=h, files={"file": ("x.jpg", raw or _jpeg(), "image/jpeg")})


def _wipe():
    with SessionLocal() as db:
        for m in (CameraTopologyVersion, CameraTopology, CameraPhoto, CameraText):
            db.execute(delete(m))
        db.commit()


def _save(client, h, base, nodes, **more):
    return client.put(URL, headers=h, json={"base_version": base, "nodes": nodes, **({"device_max": 9} | more)})


@pytest.fixture
def topo(client, admin_h):
    _wipe()
    for pid in ("D01", P1):
        assert _upload(client, admin_h, pid).status_code == 200
    r = _save(client, admin_h, 0, NODES)
    assert r.status_code == 200, r.text
    yield client.get(URL, headers=admin_h).json()
    _wipe()


def test_fields_use_system_names_and_round_trip(topo):
    assert topo["nodes"] == NODES and topo["device_max"] == 9
    assert ct.to_page(ct.to_db(NODES)) == NODES
    with SessionLocal() as db:
        n = db.get(CameraTopology, 1).data["nodes"][0]
    assert n["name_zh"] == "甲区机柜" and n["name_en"] == "Cabinet A" and n["name_sr"] == "Orman A" and n["area_sr"] == "Zona A"
    assert "name" not in n and "areaEn" not in n


def test_view_all_edit_only_when_granted(client, admin_h, leader_h, topo):
    mh = _member_h(client, admin_h)
    for h in (leader_h, mh):
        got = client.get(URL, headers=h).json()
        assert got["version"] == 1 and got["can_edit"] is False
        assert _save(client, h, 1, NODES).status_code == 403
        assert _upload(client, h, "D77").status_code == 403
        assert client.post(f"{URL}/translate", headers=h, json={"text": "柜"}).status_code == 403
    assert client.get(URL).status_code == 401
    _set_perm(client, admin_h, "leader", "camera.edit", "all")
    try:
        assert _save(client, leader_h, 1, NODES).status_code == 200
    finally:
        _set_perm(client, admin_h, "leader", "camera.edit", "none")


def test_conflict_never_overwrites(client, admin_h, topo):
    changed = copy.deepcopy(NODES)
    changed[0]["name"] = "改了"
    assert _save(client, admin_h, 1, changed).json()["version"] == 2
    r = _save(client, admin_h, 1, NODES)
    assert r.status_code == 409 and "changed by someone else" in r.json()["detail"]
    assert client.get(URL, headers=admin_h).json()["nodes"][0]["name"] == "改了"


@pytest.mark.parametrize("change", [
    lambda n: n.append(dict(n[0])),  # 编号重复
    lambda n: n[2].update(ip="1.2.3.999"),
    lambda n: n[2].update(parent="没有"),
    lambda n: n[0].update(parent="D02"),  # 成环
    lambda n: n[0].update(name=" "),
    lambda n: n[0].update(name_zh="x"),  # 存库字段名不能从页面来
    lambda n: n[0].update(photoRefs=["../x"]),
    lambda n: n[0].update(photoRefs=["D999"]),  # 照片没上传
])
def test_bad_data_is_refused(client, admin_h, topo, change):
    nodes = copy.deepcopy(NODES)
    change(nodes)
    assert _save(client, admin_h, 1, nodes).status_code == 422
    assert client.get(URL, headers=admin_h).json()["version"] == 1


def test_history_merges_quick_saves_but_keeps_first_and_restores(client, admin_h, topo):
    nodes, version = copy.deepcopy(NODES), 1
    for name in ("一", "二", "三"):
        nodes[0]["name"] = name
        version = _save(client, admin_h, version, nodes).json()["version"]
    got = client.get(f"{URL}/versions", headers=admin_h).json()
    assert [v["version"] for v in got] == [4, 1] and got[0]["summary"] == {"changed": 1} and got[0]["saved_by"]
    old = client.get(f"{URL}/versions/1", headers=admin_h).json()
    assert old["nodes"] == NODES
    # 恢复旧版单独一条，之后的修改也不并进去
    assert _save(client, admin_h, 4, old["nodes"], separate=True).json()["version"] == 5
    assert _save(client, admin_h, 5, nodes).json()["version"] == 6
    assert [v["version"] for v in client.get(f"{URL}/versions", headers=admin_h).json()] == [6, 5, 4, 1]
    with SessionLocal() as db:  # 过了 10 分钟就另起一条
        db.get(CameraTopologyVersion, 6).started_at -= timedelta(minutes=11)
        db.commit()
    _save(client, admin_h, 6, NODES)
    assert [v["version"] for v in client.get(f"{URL}/versions", headers=admin_h).json()][:2] == [7, 6]


def test_audit_lists_every_change(client, admin_h, topo):
    nodes = copy.deepcopy(NODES)
    nodes[2]["parent"] = "D01"
    nodes[2]["chNo"] = 6
    del nodes[3]
    version = _save(client, admin_h, 1, nodes).json()["version"]
    with SessionLocal() as db:
        rows = [a for a in db.scalars(select(AuditLog).where(AuditLog.entity == "camera_topology").order_by(AuditLog.id.desc()).limit(3))
                if (a.extra or {}).get("version") == version]
    got = {(a.action, a.field): (a.old_value, a.new_value) for a in rows}
    assert set(got) == {("update", "parent"), ("update", "chNo"), ("delete", None)}
    assert "D02" in str(got[("update", "parent")][0]) and "D01" in str(got[("update", "parent")][1])


def test_photos_need_signed_url_and_never_change(client, admin_h, topo):
    url = topo["photos"]["D01"]["url"]
    assert topo["photos"]["D01"]["width"] == 640
    full, small = client.get(url), client.get(url + "&thumb=1")
    assert full.content == _jpeg() and len(small.content) < len(full.content) + 1
    assert Image.open(io.BytesIO(small.content)).size == (320, 240)
    assert client.get(url.replace("photos/D01", f"photos/{P1}")).status_code == 404  # 凭据只对那一张有效
    assert _upload(client, admin_h, "D01").status_code == 200  # 同一张再传没事
    assert _upload(client, admin_h, "D01", _jpeg("blue")).status_code == 409
    assert _upload(client, admin_h, "D05", b"not a picture").status_code == 422


def test_missing_texts_skip_cameras_and_keep_manual(topo):
    todo = ct.missing_texts(ct.to_db(NODES))
    assert set(todo) == {"乙区交换机", "钥匙在值班室", "丙区"}  # 摄像头名称、译文齐全的都不翻
    with SessionLocal() as db:
        assert {t.source for t in db.scalars(select(CameraText))} == set(todo)


def test_note_takes_priority_over_identical_label():
    nodes = [{"location": {"values": ["值班室", "", ""]}}, {"note": {"values": ["值班室", "", ""]}}]
    for order in (nodes, nodes[::-1]):
        _, _, shared = ct.missing_texts(order)["值班室"]
        assert not shared


def test_worker_fills_only_empty_languages(client, admin_h, topo, monkeypatch):
    nodes = copy.deepcopy(NODES)
    nodes.append({"id": "D03", "parent": None, "code": "D03", "ip": "", "name": "丁区柜", "en": "Manual name", "sr": ""})
    _save(client, admin_h, 1, nodes)
    calls = {}

    def translate(s, *, shared=False):
        calls[s] = shared
        return translator.Translation("zh", s, "sr " + s, "en " + s)

    monkeypatch.setattr(translation_service, "translate_text", translate)
    with SessionLocal() as db:
        ids = {t.source: t.id for t in db.scalars(select(CameraText))}
    for i in ids.values():
        assert translation_service.translate_camera_text(i) == "done"
    got = client.get(URL, headers=admin_h).json()
    assert got["texts"]["丁区柜"] == {"zh": "丁区柜", "sr": "sr 丁区柜", "en": "Manual name", "source_lang": "zh"}
    assert got["nodes"] == nodes and got["version"] == 2  # 译文不进图的数据，不会和正在改的人冲突
    r = client.post(f"{URL}/translate", headers=admin_h, json={"text": "柜"})
    assert r.json() == {"source_lang": "zh", "zh": "柜", "sr": "sr 柜", "en": "en 柜"}
    assert calls == {"乙区交换机": True, "丙区": True, "丁区柜": True, "钥匙在值班室": False, "柜": False}


def test_translate_without_key_says_so(client, admin_h):
    assert client.post(f"{URL}/translate", headers=admin_h, json={"text": "柜"}).status_code == 503


def test_export_then_import_into_empty_system(client, admin_h, topo, monkeypatch):
    monkeypatch.setattr(translation_service, "translate_text", lambda s, *, shared=False: translator.Translation("zh", s, "sr " + s, "en " + s))
    with SessionLocal() as db:
        ids = db.scalars(select(CameraText.id)).all()
    for i in ids:
        translation_service.translate_camera_text(i)
    before = client.get(URL, headers=admin_h).json()
    files = {k: client.get(p["url"]).content for k, p in before["photos"].items()}
    _wipe()  # 换到空系统
    for k, raw in files.items():
        assert _upload(client, admin_h, k, raw).status_code == 200
    assert _save(client, admin_h, 0, before["nodes"], device_max=before["device_max"], texts=before["texts"], separate=True).status_code == 200
    after = client.get(URL, headers=admin_h).json()
    for k in ("nodes", "texts", "device_max"):
        assert after[k] == before[k]
    assert {k: client.get(p["url"]).content for k, p in after["photos"].items()} == files
