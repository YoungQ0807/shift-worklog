import os
import sqlite3
import tempfile
import threading
import uuid
from contextlib import closing
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

_tmp = tempfile.mkdtemp()


def _pg_url(url: str, database: str) -> str:
    # 网址里的 ?dbname= 会盖过 database，必须去掉，否则测试会连回原来的库
    u = make_url(url).difference_update_query(["dbname"]).set(database=database)
    return u.render_as_string(hide_password=False)


def _pg_admin(url: str, *sql: str) -> None:
    eng = create_engine(_pg_url(url, "postgres"), isolation_level="AUTOCOMMIT")
    with eng.connect() as c:
        for q in sql:
            c.execute(text(q))
    eng.dispose()


# 默认用临时 SQLite；设置 TEST_DATABASE_URL（账号要有建库权限）可在 PostgreSQL 上跑全部测试，
# TEST_PG_URL 是迁移测试另用的库。给的库本身不动：每个进程每次运行另建自己的库（名字随机，跑完删掉），
# 所以并行（pytest -n 4 --dist loadfile）和同时开几个测试都不冲突。这里只起名，真要跑测试时才建。
_run = f"wrtest_{uuid.uuid4().hex[:12]}"
_pg_urls = {}
_pg_made: list[tuple[str, str]] = []  # 本次真的建成了的库（连接地址，库名），结束时只删这些
for _k, _name in (("TEST_DATABASE_URL", _run), ("TEST_PG_URL", f"{_run}_mig")):
    if os.environ.get(_k):
        os.environ[_k] = _pg_urls[_k] = _pg_url(os.environ[_k], _name)
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_tmp}/test.db"
os.environ["ADMIN_PASSWORD"] = "admin123"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["RUN_SCHEDULER"] = "false"
os.environ["SEED_DEMO"] = "true"  # 测试用示例班组（1～4 班、常白班）和班长账号
os.environ["DEEPSEEK_API_KEY"] = ""  # 默认不翻译；翻译测试里单独打开

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _pg_databases():
    """建本次运行自己的库，结束时删掉。名字是随机的，遇到重名会直接报错，不会删到别人的库。"""
    try:
        for url in _pg_urls.values():
            name = make_url(url).database
            _pg_admin(url, f'CREATE DATABASE "{name}"')
            _pg_made.append((url, name))
        yield
    finally:
        for url, name in _pg_made:
            _pg_admin(url, f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture(scope="session")
def client(_pg_databases):
    with TestClient(app) as c:
        yield c


def login(client, username, password):
    r = client.post("/api/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin_h(client):
    return login(client, "admin", "admin123")


@pytest.fixture(scope="session")
def leader_h(client):
    return login(client, "t1_leader1", "t1_leader1")


@pytest.fixture(scope="session")
def _db_snapshot(client, admin_h, leader_h):
    """刚建好、管理员和班长登录过的库存一份。返回把库还原成这样的函数。"""
    from app import llm_config, translation_service
    from app.db import engine
    from app.wincc import output, store

    def reset():
        """等后台线程做完，断开连接，丢掉进程里照着旧库缓存的东西。"""
        translation_service.stop_workers()
        for t in threading.enumerate():
            if t.name.startswith(("translate-", "drawing-translate", "analysis-")):
                t.join(15)
                assert not t.is_alive(), f"后台线程 {t.name} 还在跑，不能还原数据库"
        if store.history.cache_info().currsize:
            store.history().engine.dispose()
            store.history.cache_clear()
        llm_config.invalidate()
        output._cached = None
        engine.dispose()

    url = os.environ["DATABASE_URL"]
    reset()
    if engine.dialect.name == "postgresql":
        name = make_url(url).database
        _pg_admin(url, f'CREATE DATABASE "{name}_snap" TEMPLATE "{name}"')
        _pg_made.append((url, f"{name}_snap"))

        def restore():
            reset()
            _pg_admin(url, f'DROP DATABASE "{name}" WITH (FORCE)', f'CREATE DATABASE "{name}" TEMPLATE "{name}_snap"')
    else:
        live, snap = f"{_tmp}/test.db", f"{_tmp}/snap.db"

        def copy(src, dst):  # 用 SQLite 自己的备份接口，连同 WAL 里的内容
            with closing(sqlite3.connect(src)) as a, closing(sqlite3.connect(dst, timeout=30)) as b:
                a.backup(b)

        copy(live, snap)

        def restore():
            reset()
            copy(snap, live)
            for f in Path(_tmp).glob("wincc.db*"):  # SQLite 上 WinCC 历史是单独的文件，用到时会重建
                f.unlink()
    return restore


@pytest.fixture(scope="module", autouse=True)
def _fresh_db(_db_snapshot):
    """每个测试文件都从同样的初始数据开始：文件之间互不影响，跑的顺序、分到哪个进程都没关系。"""
    _db_snapshot()


@pytest.fixture
def rollback_case(client, admin_h, leader_h, monkeypatch):
    """整个用例（包括接口内的 commit、排班和留痕）回滚，不污染其他文件共用的名册。"""
    from app.db import SessionLocal

    with SessionLocal.kw["bind"].connect() as conn:
        tx = conn.begin()
        if conn.dialect.name == "sqlite":
            conn.exec_driver_sql("BEGIN")
        monkeypatch.setitem(SessionLocal.kw, "bind", conn)
        monkeypatch.setitem(SessionLocal.kw, "join_transaction_mode", "create_savepoint")
        try:
            yield
        finally:
            tx.rollback()
