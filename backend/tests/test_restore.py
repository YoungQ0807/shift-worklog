"""从备份恢复（系统设置 → 存储与备份）：列出备份、要重新输入密码、只接受备份文件夹里的文件名、
在 Windows 上写请求并启动计划任务 WorkRecordRestore；restore.ps1 写的结果补进操作记录（只补一次）。"""

import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import restore_service as rs
from app import storage_service



@pytest.fixture
def backups(monkeypatch):
    """临时备份位置：db 文件夹里两个备份和一个不认识的文件。"""
    root = Path(tempfile.mkdtemp())
    (root / "db").mkdir()
    (root / "db" / "workrecord-20261121-0340.dump").write_bytes(b"x" * 2048)
    (root / "db" / "workrecord-20261122-0340.dump").write_bytes(b"x" * 4096)
    (root / "db" / "notes.txt").write_text("not a backup")
    monkeypatch.setattr(rs, "backup_dirs", lambda: {"backup_dir": str(root), "backup_copy_dir": ""})
    for name in (rs.REQUEST, rs.STATUS):
        (storage_service.data_dir() / name).unlink(missing_ok=True)
    yield root
    for name in (rs.REQUEST, rs.STATUS):
        (storage_service.data_dir() / name).unlink(missing_ok=True)


def test_list_and_permissions(client, admin_h, leader_h, backups):
    assert client.get("/api/storage/restore", headers=leader_h).status_code == 403
    assert client.post("/api/storage/restore", headers=leader_h, json={"file": "x", "password": "x"}).status_code == 403
    r = client.get("/api/storage/restore", headers=admin_h).json()
    assert [b["name"] for b in r["backups"]] == ["workrecord-20261122-0340.dump", "workrecord-20261121-0340.dump"]
    assert r["backups"][0]["at"] == "2026-11-22 03:40" and r["backups"][0]["size_mb"] == 0.0
    assert r["windows"] is False and r["status"] is None and r["pending"] is False
    assert r["backup_dir"].endswith("db")


def test_checks_before_starting(client, admin_h, backups):
    ok = {"file": "workrecord-20261122-0340.dump", "password": "admin123"}
    r = client.post("/api/storage/restore", headers=admin_h, json=ok | {"password": "wrong"})
    assert r.status_code == 400 and r.json()["detail"] == "wrong password"
    for bad in ("notes.txt", "../db/workrecord-20261122-0340.dump", "workrecord-20991231-0000.dump", ""):
        r = client.post("/api/storage/restore", headers=admin_h, json=ok | {"file": bad})
        assert r.status_code == 400 and r.json()["detail"] == "restore: backup not found", bad
    r = client.post("/api/storage/restore", headers=admin_h, json=ok)  # 测试环境不是 Windows
    assert r.status_code == 409 and "only on the Windows server" in r.json()["detail"]
    assert not (storage_service.data_dir() / rs.REQUEST).exists()


def test_request_on_windows(client, admin_h, backups, monkeypatch):
    """Windows 上：写 restore-request.json、启动计划任务、留痕；已经有一个在恢复 → 409；任务不存在 → 409 并删掉请求。"""
    calls = []
    monkeypatch.setattr(rs, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(rs.subprocess, "run", lambda args, **kw: calls.append(args) or SimpleNamespace(returncode=0))
    r = client.post("/api/storage/restore", headers=admin_h, json={"file": "workrecord-20261121-0340.dump", "password": "admin123"})
    assert r.status_code == 202, r.text
    assert calls == [["schtasks", "/Run", "/TN", "WorkRecordRestore"]]
    req = json.loads((storage_service.data_dir() / rs.REQUEST).read_text(encoding="utf-8"))
    assert req["file"] == "workrecord-20261121-0340.dump" and req["id"] == r.json()["id"] and req["by_id"]
    assert client.get("/api/storage/restore", headers=admin_h).json()["pending"] is True
    # 还没处理完又点一次
    r2 = client.post("/api/storage/restore", headers=admin_h, json={"file": "workrecord-20261121-0340.dump", "password": "admin123"})
    assert r2.status_code == 409 and "already running" in r2.json()["detail"]
    hist = client.get("/api/audit", headers=admin_h, params={"entity": "setting"}).json()
    items = hist["items"] if isinstance(hist, dict) else hist
    assert any(x.get("action") == "restore_request" for x in items)
    # 计划任务还没装（旧版本没有）
    (storage_service.data_dir() / rs.REQUEST).unlink()
    monkeypatch.setattr(rs.subprocess, "run", lambda args, **kw: SimpleNamespace(returncode=1))
    r = client.post("/api/storage/restore", headers=admin_h, json={"file": "workrecord-20261121-0340.dump", "password": "admin123"})
    assert r.status_code == 409 and "restore task not found" in r.json()["detail"]
    assert not (storage_service.data_dir() / rs.REQUEST).exists()


def test_finished_restore_is_audited_once(client, admin_h, backups):
    """restore.ps1 做完写 restore-status.json；第一次查看时补写一条操作记录，之后不再重复。"""
    me = client.get("/api/auth/me", headers=admin_h).json()
    status_file = storage_service.data_dir() / rs.STATUS
    running = {"id": "abc", "state": "running", "started": "2026-11-29 20:00:00", "at": "2026-11-29 20:00:05",
               "file": "workrecord-20261122-0340.dump", "safety_backup": "", "by": "Admin", "by_id": me["id"], "message": ""}
    status_file.write_text(json.dumps(running), encoding="utf-8")
    assert client.get("/api/storage/restore", headers=admin_h).json()["status"]["state"] == "running"

    def restores():
        hist = client.get("/api/audit", headers=admin_h, params={"entity": "setting"}).json()
        return [x for x in (hist["items"] if isinstance(hist, dict) else hist) if x.get("action") == "restore"]

    assert restores() == []  # 还没做完不写
    status_file.write_text(json.dumps(running | {"state": "done", "safety_backup": "workrecord-20261129-2000.dump"}),
                           encoding="utf-8-sig")  # PowerShell 写的可能带 BOM
    st = client.get("/api/storage/restore", headers=admin_h).json()["status"]
    assert st["state"] == "done" and st["audited"] is True
    client.get("/api/storage/restore", headers=admin_h)
    rows = restores()
    assert len(rows) == 1 and "workrecord-20261129-2000.dump" in json.dumps(rows[0], ensure_ascii=False)
    # 恢复回去的数据里没有这个账号了：照样记，只是不写是谁
    status_file.write_text(json.dumps(running | {"state": "failed", "by_id": 99999, "message": "boom"}), encoding="utf-8")
    client.get("/api/storage/restore", headers=admin_h)
    assert len(restores()) == 2
