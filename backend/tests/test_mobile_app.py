"""安卓 App：安装包、版本号和局域网发现接口均可在登录前访问。"""

from app.storage_service import data_dir


def test_app_info_and_download(client):
    d = data_dir() / "app"
    for f in ("workrecord.apk", "version.txt"):
        (d / f).unlink(missing_ok=True)
    assert client.get("/api/app-info").json()["version"] is None
    assert client.get("/app.apk").status_code == 404
    d.mkdir(parents=True, exist_ok=True)
    (d / "workrecord.apk").write_bytes(b"PK fake apk")
    (d / "version.txt").write_text("1.0.0\n", encoding="utf-8")
    assert client.get("/api/app-info").json() == {"version": "1.0.0", "url": "/app.apk"}
    r = client.get("/app.apk")
    assert r.status_code == 200 and r.content == b"PK fake apk"
    assert r.headers["content-type"] == "application/vnd.android.package-archive"


def test_discover_without_login(client, admin_h):
    empty = dict.fromkeys(("zh", "sr", "en"), "")
    old = client.get("/api/branding").json()
    try:
        assert client.put("/api/branding", json=empty, headers=admin_h).status_code == 200
        response = client.get("/api/discover")
        assert response.status_code == 200
        assert response.json() == {"system": "workrecord", "name": empty, "version": 1}
        assert response.headers["cache-control"] == "no-store"
        assert "access-control-allow-origin" not in response.headers

        name = {"zh": "选矿厂", "sr": "Flotacija", "en": "Flotation plant"}
        assert client.put("/api/branding", json=name, headers=admin_h).status_code == 200
        assert client.get("/api/discover").json()["name"] == name
    finally:
        assert client.put("/api/branding", json=old, headers=admin_h).status_code == 200


def test_discover_cors(client):
    for method, status in (("GET", 200), ("OPTIONS", 204)):
        for origin in ("https://localhost", "http://localhost", "https://evil.example"):
            response = client.request(method, "/api/discover", headers={
                "Origin": origin, "Access-Control-Request-Method": "GET",
            })
            assert response.status_code == status
            assert response.headers["cache-control"] == "no-store"
            if origin == "https://evil.example":
                assert "access-control-allow-origin" not in response.headers
                assert "vary" not in response.headers
            else:
                assert response.headers["access-control-allow-origin"] == origin
                assert response.headers["vary"] == "Origin"
                if method == "OPTIONS":
                    assert response.headers["access-control-allow-methods"] == "GET"
            if method == "OPTIONS":
                assert response.content == b""

    response = client.get("/api/app-info", headers={"Origin": "https://localhost"})
    assert "access-control-allow-origin" not in response.headers


def test_manifest_name_follows_branding(client, admin_h):
    """装到桌面 / 主屏幕的应用名称跟着「系统名称」走。"""
    from app.main import STATIC_DIR, manifest_with_name

    base = {"name": "工作记录 · Radni dnevnik", "short_name": "工作记录", "icons": [1]}
    assert manifest_with_name(base, {}) == base
    assert manifest_with_name(base, {"zh": "MICA", "sr": "MICA", "en": "MICA"}) == {**base, "name": "MICA", "short_name": "MICA"}
    assert manifest_with_name(base, {"zh": "选矿厂", "sr": "Flotacija", "en": "Plant"})["name"] == "选矿厂 · Flotacija"
    assert manifest_with_name(base, {"zh": "", "sr": "", "en": "Plant"})["short_name"] == "Plant"
    if not (STATIC_DIR / "manifest.webmanifest").is_file():
        return  # 没构建前端时没有这个文件
    old = client.get("/api/branding").json()
    try:
        assert client.put("/api/branding", json={"zh": "MICA", "sr": "MICA", "en": "MICA"}, headers=admin_h).status_code == 200
        r = client.get("/manifest.webmanifest")
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/manifest+json")
        assert r.headers["cache-control"] == "no-cache"
        assert r.json()["name"] == "MICA" and r.json()["short_name"] == "MICA" and r.json()["icons"]
    finally:
        assert client.put("/api/branding", json=old, headers=admin_h).status_code == 200
