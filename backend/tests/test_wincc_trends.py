from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import AuditLog, Role, User, WinccPoint, WinccTrendGroup

URL = "/api/wincc/trend-groups"


def test_groups(client, admin_h, leader_h):
    assert client.get(URL, headers=leader_h).status_code == 403
    with SessionLocal() as db:
        point = WinccPoint(source="T", item_id="DEMO_TREND", kind="number")
        db.add(point)
        role = db.scalar(select(Role).where(Role.code == "leader"))
        old = role.permissions
        role.permissions = old | {"wincc.view": "all"}
        db.commit()
        pid = point.id
        try:
            assert client.get("/api/wincc/sources/diagnostics", headers=leader_h).status_code == 403
            assert client.get(URL, headers=leader_h).json() == dict(last=None, groups=[])
            body = dict(point_ids=[pid], span=3600, name="B")

            def create(**changes):
                return client.post(URL, headers=leader_h, json=body | changes)

            for fields in [
                dict(name=" "),
                dict(name="x" * 61),
                dict(span=60),
                dict(point_ids=[]),
                dict(point_ids=list(range(1, 10))),
            ]:
                assert create(**fields).status_code == 422
            missing = create(point_ids=[2147483647])
            assert missing.status_code == 404 and missing.json()["detail"] == "wincc point not found"
            row = create(name="  B ", point_ids=[pid, pid]).json()
            assert row == body | dict(id=row["id"])
            url = f"{URL}/{row['id']}"
            assert client.get(URL, headers=admin_h).json()["groups"] == []
            assert client.post(URL, headers=admin_h, json=body).is_success
            for r in [client.put(url, headers=admin_h, json=body), client.delete(url, headers=admin_h)]:
                assert r.status_code == 404 and r.json()["detail"] == "wincc trend group not found"
            a = create(name="A").json()
            assert client.get(URL, headers=leader_h).json()["groups"] == [a, row]
            for r in [create(), client.put(url, headers=leader_h, json=body | dict(name="A"))]:
                assert r.status_code == 409 and r.json()["detail"] == "duplicate wincc trend group"
            assert client.put(url, headers=leader_h, json=body | dict(name="C")).json()["name"] == "C"
            # 只传名字 = 只改名，不动点和时间
            assert client.put(url, headers=leader_h, json=dict(name="D")).json() == row | dict(name="D")
            assert client.post(URL, headers=leader_h, json=dict(name="E")).status_code == 422
            assert client.delete(url, headers=leader_h).status_code == 204
            assert client.delete(url, headers=leader_h).status_code == 404
            assert client.put(URL + "/last", headers=leader_h, json=dict(point_ids=[], span=28800)).is_success
            for i in range(29):
                assert create(name=str(i)).is_success
            full = create()
            assert full.status_code == 409 and full.json()["detail"] == "too many wincc trend groups"
        finally:
            role.permissions = old
            db.commit()


def test_concurrent_last(client, admin_h):
    body = dict(point_ids=[], span=2592000)
    barrier = Barrier(2)

    def save():
        return client.put(URL + "/last", headers=admin_h, json=body).json()

    def first(_):
        barrier.wait(timeout=10)
        return save()

    def count():
        with SessionLocal() as db:
            return db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.entity == "wincc_trend_group"))

    before = count()
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(first, range(2))) == [body, body]
    assert save() == body and count() == before + 1
    assert client.get(URL, headers=admin_h).json()["last"] == body
    with SessionLocal() as db:
        uid = db.scalar(select(User.id).where(User.username == "admin"))
        row = db.scalars(select(WinccTrendGroup).filter_by(user_id=uid, name="")).one()
        assert client.delete(f"{URL}/{row.id}", headers=admin_h).status_code == 404


def test_unused_account_cascades_preferences(client, admin_h):
    with SessionLocal() as db:
        user = User(username="demo_unused_wincc", full_name="DEMO", role="admin", password_hash="unused")
        db.add(user)
        db.flush()
        db.add(WinccTrendGroup(user_id=user.id, name="", point_ids=[], span=3600))
        db.commit()
        assert client.delete(f"/api/users/{user.id}", headers=admin_h).status_code == 204
        assert db.scalar(select(WinccTrendGroup.id).filter_by(user_id=user.id)) is None
