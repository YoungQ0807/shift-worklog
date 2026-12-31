"""在线更新（系统设置 → 系统更新）：检查新版本、要重新输入密码、只装 master 最新版、
在 Windows 上写请求并启动计划任务 WorkRecordUpdate；update.ps1 写的结果补进操作记录（只补一次）。"""

import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from app import restore_service, secretbox, storage_service
from app import update_service as us
from app.config import get_settings
from app.db import SessionLocal, engine
from app.models import AppSetting, AuditLog, SystemUpdate

ROOT = Path(__file__).resolve().parents[2]
OLD, NEW = "a" * 40, "b" * 40
FILES = (us.REQUEST, us.STATUS, restore_service.REQUEST, restore_service.STATUS)
TOKEN_URL = "/api/system-update/token"
PAT = "github_pat_" + "a" * 25 + "1234"
OTHER = "github_pat_" + "b" * 25 + "5678"
EMPTY = {"set": False, "source": None, "hint": "", "expires": None}


def commit(title, sha="c" * 40, parents=1):
    return {"sha": sha, "parents": [{}] * parents,
            "commit": {"message": f"{title}\n\nbody", "committer": {"date": "2026-12-24T08:00:00Z"}}}


@pytest.fixture
def calls():
    return []


@pytest.fixture
def github(monkeypatch, tmp_path, calls):
    """假的 GitHub：master 最新 = NEW，现在装的 = OLD。"""
    gh = {"commits/master": (200, commit("x", NEW)),
          f"compare/{OLD}...{NEW}": (200, {"status": "ahead", "commits": [commit("先做的"), commit("后做的"), commit("Merge", parents=2)]})}

    def send(self, request):
        calls.append(request)
        result = gh[str(request.url).removeprefix(us.REPO_API + "/")]
        if callable(result):
            return result(request)
        code, body = result
        return httpx.Response(code, json=body)

    # 只替换传输层，让 httpx 真的执行认证头、跳转和日志逻辑。
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", send)
    monkeypatch.setattr(get_settings(), "github_update_token", "")
    ver = tmp_path / "version.txt"
    ver.write_text(f"{OLD} 2026-12-20T10:00:00+01:00\n")
    monkeypatch.setattr(us, "VERSION_FILE", ver)
    clean = lambda: [(storage_service.data_dir() / n).unlink(missing_ok=True) for n in FILES]  # noqa: E731
    def reset():
        clean()
        with SessionLocal() as db:
            db.query(SystemUpdate).delete()
            db.query(AppSetting).filter_by(key="update_token").delete()
            db.commit()

    monkeypatch.setattr(us, "threading", SimpleNamespace(Thread=lambda target, **kw: SimpleNamespace(start=target)))
    monkeypatch.setattr(us, "_backfill", lambda db: None)  # 别的测试留下的操作记录不算；test_history_backfill 单独测
    reset()
    yield gh
    reset()


@pytest.fixture
def windows(monkeypatch):
    calls = []
    monkeypatch.setattr(us, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(us.subprocess, "run", lambda args, **kw: calls.append(args) or SimpleNamespace(returncode=0))
    return calls


def test_admin_only(client, leader_h, github, calls):
    assert client.get("/api/system-update", headers=leader_h).status_code == 403
    assert client.post("/api/system-update/check", headers=leader_h).status_code == 403
    assert client.post("/api/system-update", headers=leader_h, json={"sha": NEW, "password": "x"}).status_code == 403
    assert client.put(TOKEN_URL, headers=leader_h, json={"token": PAT}).status_code == 403
    assert not calls


def test_check(client, admin_h, github, calls):
    st = client.get("/api/system-update", headers=admin_h).json()
    assert st["token"] == EMPTY
    assert st["current"]["sha"] == OLD and st["status"] is None and st["pending"] is st["stuck"] is st["windows"] is False
    r = client.post("/api/system-update/check", headers=admin_h).json()
    assert r["newer"] is True and r["latest"]["sha"] == NEW
    assert [c["title"] for c in r["commits"]] == ["后做的", "先做的"]  # 新的在前，不列合并提交
    assert len(calls) == 2 and all("Authorization" not in req.headers for req in calls)
    # GitHub 上没有现在这个版本、或不知道现在是哪个版本：照样能更新，只是列不出内容
    github[f"compare/{OLD}...{NEW}"] = (404, {})
    assert client.post("/api/system-update/check", headers=admin_h).json() == {"latest": r["latest"], "newer": True, "commits": []}
    us.VERSION_FILE.write_text("$Format:%H %cI$\n")
    assert client.get("/api/system-update", headers=admin_h).json()["current"] is None
    assert client.post("/api/system-update/check", headers=admin_h).json()["newer"] is True
    us.VERSION_FILE.write_text(f"{NEW} 2026-12-24T08:00:00Z\n")
    assert client.post("/api/system-update/check", headers=admin_h).json()["newer"] is False
    # 服务器上不了网
    github["commits/master"] = lambda req: (_ for _ in ()).throw(httpx.ConnectError("no route"))
    r = client.post("/api/system-update/check", headers=admin_h)
    assert r.status_code == 502 and r.json()["detail"] == "update: cannot reach GitHub: no route"


def _token_audit():
    with SessionLocal() as db:
        return db.query(AuditLog).filter_by(action="system_update_token").order_by(AuditLog.id).all()


def test_token_save_use_clear(client, admin_h, github, calls, windows):
    before = len(_token_audit())
    expires = "2030-02-01 00:00:00 UTC"
    github["commits/master"] = lambda req: httpx.Response(
        200, json=commit("x", NEW), headers={"GitHub-Authentication-Token-Expiration": expires})
    r = client.put(TOKEN_URL, headers=admin_h, json={"token": f"  {PAT}\n"})
    info = {"set": True, "source": "db", "hint": "…1234", "expires": expires}
    assert r.status_code == 200 and r.json() == info
    with SessionLocal() as db:
        value = db.get(AppSetting, "update_token").value
        assert set(value) == {"token_enc", "expires"} and value["expires"] == expires
        assert PAT not in json.dumps(value) and secretbox.decrypt(value["token_enc"]) == PAT
    r = client.get("/api/system-update", headers=admin_h)
    assert PAT not in r.text and r.json()["token"] == info
    assert client.post("/api/system-update/check", headers=admin_h).status_code == 200
    _installed(NEW)
    assert len(_history(client, admin_h)[0]["commits"]) == 2
    r = client.post("/api/system-update", headers=admin_h, json={"sha": NEW, "password": "admin123"})
    assert r.status_code == 202 and PAT not in (storage_service.data_dir() / us.REQUEST).read_text()
    assert [str(req.url).removeprefix(us.REPO_API + "/") for req in calls] == [
        "commits/master", "commits/master", f"compare/{OLD}...{NEW}", f"compare/{OLD}...{NEW}", "commits/master"]
    assert all(req.headers["Authorization"] == f"Bearer {PAT}" for req in calls)

    r = client.put(TOKEN_URL, headers=admin_h, json={"token": "   "})
    assert r.json() == EMPTY and len(calls) == 5
    with SessionLocal() as db:
        assert db.get(AppSetting, "update_token") is None
    rows = _token_audit()[before:]
    assert [json.loads(row.new_value) for row in rows] == [{"token": "changed"}, {"token": "cleared"}]
    for row in rows:
        assert (row.entity, row.entity_id, row.old_value, row.extra) == ("setting", "update", None, None)
        assert row.user_id and PAT not in str(vars(row))


@pytest.mark.parametrize("body", [{"token": PAT * 10}, {"token": [PAT]}, {"missing": PAT}, PAT])
def test_invalid_body_does_not_echo_token(client, admin_h, github, calls, body):
    r = client.put(TOKEN_URL, headers=admin_h, json=body)
    assert r.status_code == 422 and PAT not in r.text and not calls


@pytest.mark.parametrize("bad", ["ghp_" + "a" * 30, "github_pat_" + "a" * 19, "github_pat_" + "a" * 251, PAT + "-"])
def test_fine_grained_only(client, admin_h, github, calls, bad):
    r = client.put(TOKEN_URL, headers=admin_h, json={"token": bad})
    assert r.status_code == 400 and r.json()["detail"] == "update: only fine-grained tokens are accepted"
    assert not calls and not us.effective_token()


@pytest.mark.parametrize("code, expected, detail", [
    (401, 400, "GitHub token invalid or expired"),
    (404, 400, "GitHub repository not accessible"),
    (500, 502, "cannot reach GitHub: HTTP 500"),
    (None, 502, "cannot reach GitHub: ConnectError"),
    (200, 502, "cannot reach GitHub: invalid response"),
])
def test_failed_validation_keeps_old_token(client, admin_h, github, calls, caplog, code, expected, detail):
    assert client.put(TOKEN_URL, headers=admin_h, json={"token": PAT}).status_code == 200
    before = len(_token_audit())
    with SessionLocal() as db:
        original = db.get(AppSetting, "update_token").value

    def fail(req):
        if not code:
            raise httpx.ConnectError(f"bad header {OTHER}", request=req)
        # httpx 的 INFO 日志包含 reason_phrase，错误响应也可能回显令牌。
        return httpx.Response(code, content=OTHER, extensions={"reason_phrase": OTHER.encode()})

    caplog.set_level(logging.INFO)
    github["commits/master"] = fail
    r = client.put(TOKEN_URL, headers=admin_h, json={"token": OTHER})
    assert calls[-1].headers["Authorization"] == f"Bearer {OTHER}"
    assert r.status_code == expected and r.json()["detail"] == f"update: {detail}"
    with SessionLocal() as db:
        with pytest.raises(RuntimeError) as err:
            us.save_token(db, OTHER)
        assert err.value.__cause__ is err.value.__context__ is None
        assert db.get(AppSetting, "update_token").value == original
    assert us.effective_token() == PAT and len(_token_audit()) == before
    assert OTHER not in caplog.text and PAT not in caplog.text


def test_env_fallback_and_update_token_cli(client, admin_h, github, calls, monkeypatch):
    def output(env_token):
        env = dict(os.environ, GITHUB_UPDATE_TOKEN=env_token)
        return subprocess.run([sys.executable, "-m", "app.update_token"], env=env,
                              capture_output=True, text=True, check=True).stdout

    assert output("") == ""
    monkeypatch.setattr(get_settings(), "github_update_token", OTHER)
    env_info = {"set": True, "source": "env", "hint": "…5678", "expires": None}
    assert client.get("/api/system-update", headers=admin_h).json()["token"] == env_info
    assert client.post("/api/system-update/check", headers=admin_h).status_code == 200
    assert calls[0].headers["Authorization"] == f"Bearer {OTHER}"
    r = client.put(TOKEN_URL, headers=admin_h, json={"token": PAT})
    assert r.json() == {"set": True, "source": "db", "hint": "…1234", "expires": None}
    assert output(OTHER) == PAT + "\n"
    with SessionLocal() as db:
        db.get(AppSetting, "update_token").value = {"token_enc": "broken", "expires": "old"}
        db.commit()
        assert us.token_info(db) == env_info
    assert output(OTHER) == OTHER + "\n"
    assert client.put(TOKEN_URL, headers=admin_h, json={"token": ""}).json() == env_info


@pytest.mark.parametrize("url", ["https://example.invalid/next", "https://api.github.com/repos/other/project"])
def test_token_stays_in_repo(client, admin_h, github, calls, url):
    github["commits/master"] = lambda req: httpx.Response(302, headers={"Location": url})
    github[url] = (200, commit("x", NEW))
    assert client.put(TOKEN_URL, headers=admin_h, json={"token": PAT}).status_code == 200
    first, redirected = calls
    assert first.headers["Authorization"] == f"Bearer {PAT}"
    assert str(redirected.url) == url and "Authorization" not in redirected.headers


def test_token_echo_is_not_forwarded_or_stored(client, admin_h, github, calls, caplog):
    caplog.set_level(logging.INFO)
    github["commits/master"] = lambda req: httpx.Response(302, headers={"Location": f"https://example.invalid/{PAT}"})
    r = client.put(TOKEN_URL, headers=admin_h, json={"token": PAT})
    assert r.status_code == 502 and PAT not in r.text and len(calls) == 1
    github["commits/master"] = lambda req: httpx.Response(
        200, json=commit("x", NEW), headers={"github-authentication-token-expiration": PAT})
    r = client.put(TOKEN_URL, headers=admin_h, json={"token": PAT})
    assert r.status_code == 502 and PAT not in r.text and not us.effective_token()
    assert PAT not in caplog.text


def test_save_and_clear_leave_commit_to_caller(github):
    with SessionLocal() as db:
        us.save_token(db, PAT)
        db.rollback()
        assert us.token_info(db) == EMPTY
        db.rollback()
        us.save_token(db, PAT)
        db.commit()
        us.save_token(db, "")
        db.rollback()
        assert us.effective_token() == PAT


def test_token_concurrent_saves(client, admin_h, github):
    # 两次验证必须能同时到达 GitHub，且不占连接或写锁。
    waiting = threading.Barrier(2, timeout=5)
    connections = []

    def validate(req):
        waiting.wait()
        connections.append(engine.pool.checkedout())
        waiting.wait()
        return httpx.Response(200, json=commit("x", NEW))

    def save(token):
        r = client.put(TOKEN_URL, headers=admin_h, json={"token": token})
        assert r.status_code == 200 and r.json()["hint"] == "…" + token[-4:]

    github["commits/master"] = validate
    before = len(_token_audit())
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(save, [PAT, OTHER]))
    assert connections == [0, 0]
    assert us.effective_token() in (PAT, OTHER) and len(_token_audit()) == before + 2


def test_history_404_is_retryable_without_repository_access(client, admin_h, github, calls, monkeypatch):
    _history(client, admin_h)
    _installed(NEW)
    github[f"compare/{OLD}...{NEW}"] = (404, {})
    github["commits/master"] = (404, {})
    row = _history(client, admin_h)[0]
    assert row["commits"] is None
    url = f"/api/system-update/history/{row['id']}/commits"
    r = client.post(url, headers=admin_h)
    assert r.status_code == 502 and r.json()["detail"] == "update: GitHub repository not accessible"
    assert _history(client, admin_h)[0]["commits"] is None
    assert len(calls) == 4 and all("Authorization" not in req.headers for req in calls)
    monkeypatch.setattr(get_settings(), "github_update_token", PAT)
    github["commits/master"] = (200, commit("x", NEW))
    assert client.post(url, headers=admin_h).json()["commits"] == []
    assert _history(client, admin_h)[0]["commits"] == []
    assert len(calls) == 6 and all(req.headers["Authorization"] == f"Bearer {PAT}" for req in calls[-2:])


def test_fetch_releases_connection_and_preserves_concurrent_result(client, admin_h, github, monkeypatch):
    monkeypatch.setattr(get_settings(), "github_update_token", PAT)
    _history(client, admin_h)
    _installed(NEW)
    winner = [{"title": "先取到的", "date": "2026-12-25"}]
    connections = []

    def compare(req):
        connections.append(engine.pool.checkedout())
        with SessionLocal() as db:
            db.query(SystemUpdate).filter_by(sha=NEW).one().commits = winner
            db.commit()
        return httpx.Response(404)

    github[f"compare/{OLD}...{NEW}"] = compare
    assert _history(client, admin_h)[0]["commits"] == winner
    assert connections == [0]


def test_checks_before_starting(client, admin_h, github, monkeypatch):
    def post(**kw):
        return client.post("/api/system-update", headers=admin_h, json={"sha": NEW, "password": "admin123"} | kw)

    assert post(password="wrong").json()["detail"] == "wrong password"
    assert post(sha="../evil").status_code == 422
    assert "only on the Windows server" in post().json()["detail"]
    monkeypatch.setattr(us, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(us.subprocess, "run", lambda *a, **k: pytest.fail("不该启动"))
    r = post(sha="d" * 40)  # 不是 master 最新的（别人 fork 的提交，或者刚好又有了新版本）
    assert r.status_code == 409 and "check again" in r.json()["detail"]
    (storage_service.data_dir() / restore_service.REQUEST).write_text("{}")
    assert "already running" in post().json()["detail"]
    assert not us.pending()


def test_request_on_windows(client, admin_h, github, windows, monkeypatch):
    body = {"sha": NEW, "password": "admin123"}
    r = client.post("/api/system-update", headers=admin_h, json=body)
    assert r.status_code == 202, r.text
    assert windows == [["schtasks", "/Run", "/TN", "WorkRecordUpdate"]]
    f = storage_service.data_dir() / us.REQUEST
    req = json.loads(f.read_text(encoding="utf-8"))
    assert req["sha"] == NEW and req["id"] == r.json()["id"] and req["by_id"]
    st = client.get("/api/system-update", headers=admin_h).json()
    assert st["pending"] is True and st["stuck"] is False
    assert "already running" in client.post("/api/system-update", headers=admin_h, json=body).json()["detail"]
    # 更新时也不能开始恢复
    r = client.post("/api/storage/restore", headers=admin_h, json={"file": "x", "password": "admin123"})
    assert r.status_code == 409 and "already running" in r.json()["detail"]
    # 计划任务一直没启动：页面能看出来，也可以重新提交
    old = time.time() - 90
    os.utime(f, (old, old))
    assert client.get("/api/system-update", headers=admin_h).json()["stuck"] is True
    assert client.post("/api/system-update", headers=admin_h, json=body).status_code == 202
    # 计划任务还没装
    f.unlink()
    monkeypatch.setattr(us.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=1))
    r = client.post("/api/system-update", headers=admin_h, json=body)
    assert r.status_code == 409 and "update task not found" in r.json()["detail"] and not f.exists()


def test_finished_update_is_audited_once(client, admin_h, github):
    me = client.get("/api/auth/me", headers=admin_h).json()
    f = storage_service.data_dir() / us.STATUS
    st = {"id": "abc", "state": "running", "step": "prepare", "started": "2026-12-24 20:00:00", "at": "2026-12-24 20:01:00",
          "sha": NEW, "by": "Admin", "by_id": me["id"], "message": ""}

    def rows():
        client.get("/api/system-update", headers=admin_h)
        hist = client.get("/api/audit", headers=admin_h, params={"entity": "setting"}).json()
        return [x for x in (hist["items"] if isinstance(hist, dict) else hist) if x.get("action") == "system_update"]

    f.write_text(json.dumps(st), encoding="utf-8")
    assert rows() == [] and us.busy()
    f.write_text(json.dumps(st | {"state": "done"}), encoding="utf-8-sig")  # PowerShell 写的可能带 BOM
    assert len(rows()) == 1 and len(rows()) == 1 and not us.busy()
    # 更新到一半停电：状态一直是 running，过了最长时间就算失败，不会永远不能再更新
    f.write_text(json.dumps(st), encoding="utf-8")
    old = time.time() - us.STALE_SECONDS - 60
    os.utime(f, (old, old))
    assert not us.busy() and us.status()["state"] == "failed"
    assert len(rows()) == 2


def _history(client, h):
    r = client.get("/api/system-update/history", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def _installed(sha):
    us.VERSION_FILE.write_text(f"{sha} 2026-12-24T08:00:00Z\n")


def test_every_update_is_kept_with_its_changes(client, admin_h, leader_h, github):
    assert client.get("/api/system-update/history", headers=leader_h).status_code == 403
    assert client.post("/api/system-update/history/1/commits", headers=leader_h).status_code == 403
    first = _history(client, admin_h)
    assert [(x["sha"], x["from_sha"], x["commits"]) for x in first] == [(OLD, None, None)]
    # 网页更新：新版本已经启动、但还没确认能用时先不记（可能自动退回）
    f = storage_service.data_dir() / us.STATUS
    st = {"id": "h1", "state": "running", "step": "start", "started": "2026-12-24 20:00:00", "at": "2026-12-24 20:09:00",
          "sha": NEW, "by": "Admin", "by_id": None, "message": ""}
    f.write_text(json.dumps(st), encoding="utf-8")
    _installed(NEW)
    assert len(_history(client, admin_h)) == 1
    f.write_text(json.dumps(st | {"state": "done"}), encoding="utf-8")
    rows = _history(client, admin_h)
    assert len(rows) == 2 and len(_history(client, admin_h)) == 2  # 只记一次
    assert (rows[0]["sha"], rows[0]["from_sha"], rows[0]["by_name"]) == (NEW, OLD, "Admin")
    at = datetime.fromisoformat(rows[0]["installed_at"].replace("Z", "+00:00"))
    assert at == datetime(2026, 12, 24, 20, 9).astimezone()
    rows = _history(client, admin_h)
    assert [c["title"] for c in rows[0]["commits"]] == ["后做的", "先做的"]
    # 之后在服务器上运行脚本更新，当时 GitHub 连不上：照样记下，内容可以再取
    third = "d" * 40
    github[f"compare/{NEW}...{third}"] = (500, {})
    _installed(third)
    row = _history(client, admin_h)[0]
    assert (row["sha"], row["from_sha"], row["by_name"], row["commits"]) == (third, NEW, None, None)
    url = f"/api/system-update/history/{row['id']}/commits"
    assert client.post(url, headers=admin_h).status_code == 502
    github[f"compare/{NEW}...{third}"] = (200, {"status": "ahead", "commits": [commit("第三次")]})
    assert [c["title"] for c in client.post(url, headers=admin_h).json()["commits"]] == ["第三次"]
    assert [x["sha"] for x in _history(client, admin_h)] == [third, NEW, OLD]


def test_failed_update_is_not_history(client, admin_h, github):
    _history(client, admin_h)
    (storage_service.data_dir() / us.STATUS).write_text(json.dumps(
        {"id": "h2", "state": "failed", "at": "2026-12-24 20:09:00", "sha": NEW, "by": "Admin", "by_id": None, "message": "x"}), encoding="utf-8")
    assert [x["sha"] for x in _history(client, admin_h)] == [OLD]


def test_first_record_uses_previous_version(client, admin_h, github, monkeypatch, tmp_path):
    ver = tmp_path / "app/backend/app/version.txt"
    prev = tmp_path / "app-previous/backend/app/version.txt"
    for p, sha in ((ver, NEW), (prev, OLD)):
        p.parent.mkdir(parents=True)
        p.write_text(f"{sha} 2026-12-24T08:00:00Z\n")
    monkeypatch.setattr(us, "VERSION_FILE", ver)
    _history(client, admin_h)
    row, = _history(client, admin_h)
    assert row["from_sha"] == OLD and len(row["commits"]) == 2


def test_history_backfill(client, admin_h, github, monkeypatch):
    monkeypatch.undo()  # 用真的 _backfill；下面不碰网络和版本文件
    a, b = "1" * 40, "2" * 40
    with SessionLocal() as db:
        start = db.query(SystemUpdate).count()
        assert start == 0
        for sha, ok in ((a, True), (b, False), (b, True)):
            db.add(AuditLog(action="system_update", entity="setting", entity_id="update", new_value=json.dumps(
                {"sha": sha, "ok": ok, "by": "Admin", "finished": "2026-12-24 20:09:00"})))
        db.flush()
        us._backfill(db)
        rows = [(x.sha, x.from_sha) for x in db.query(SystemUpdate).order_by(SystemUpdate.id)]
        assert rows[-2:] == [(a, rows[-3][0] if len(rows) > 2 else None), (b, a)]
        db.rollback()


def test_scripts_match_backend():
    """任务名、仓库、文件名、步骤名在 PowerShell、后端、网页三处要一致。"""
    common = (ROOT / "deploy/windows/common.ps1").read_text(encoding="utf-8-sig")
    update = (ROOT / "deploy/windows/update.ps1").read_text(encoding="utf-8-sig")
    assert f"$TaskUpdate = '{us.TASK}'" in common
    assert f"$UpdateRepoUrl = '{us.REPO_API.replace('api.github.com/repos', 'github.com')}'" in common
    assert f"$UpdateRepoApi = '{us.REPO_API}'" in common and "-m app.update_token" in common
    assert us.REQUEST in update and us.STATUS in common
    steps = set(re.findall(r"Set-UpdateStep '(\w+)'", update))
    i18n = (ROOT / "frontend/src/i18n.js").read_text(encoding="utf-8")
    blocks = re.findall(r"updSteps: \{(.*?)\}", i18n)
    assert steps and len(blocks) == 3
    for b in blocks:
        assert steps <= set(re.findall(r"(\w+):", b))
    # 版本号靠 GitHub 打 ZIP 时填
    assert (ROOT / "backend/app/version.txt").read_text().strip() == "$Format:%H %cI$"
    assert "backend/app/version.txt export-subst" in (ROOT / ".gitattributes").read_text(encoding="utf-8")
