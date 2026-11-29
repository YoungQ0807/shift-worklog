"""从备份恢复（网页「系统设置 → 存储与备份 → 从备份恢复」，仅系统管理员）。

真正恢复的是 deploy/windows/restore.ps1：程序本身就在用这个数据库，恢复时必须停下来，所以和「访问地址」一样：
网页把要恢复的备份写进 data\\restore-request.json，再启动计划任务 WorkRecordRestore（以 SYSTEM 运行
restore.ps1 -FromFile）。脚本先自动备份一次当前数据，再停服务、恢复数据库和照片、启动服务，
进度和结果写进 data\\restore-status.json。

恢复会把操作记录（audit_log）也换成备份里的，所以「谁在什么时候恢复了哪个备份」记在 restore-status.json 里，
程序启动后（以及页面查状态时）由 audit_finished() 补写进操作记录。
"""

import json
import os
import re
import subprocess
import uuid
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from . import audit
from .models import User
from .storage_service import backup_dirs, data_dir

TASK = "WorkRecordRestore"  # deploy/windows/common.ps1 的 $TaskRestore
NAME_RE = re.compile(r"^workrecord-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})\.dump$")  # backup.ps1 生成的文件名
REQUEST = "restore-request.json"
STATUS = "restore-status.json"


def backup_dir() -> Path:
    """数据库备份所在目录：备份位置（没设 = C:\\WorkRecord\\backups）下的 db。和 backup.ps1 一致。"""
    target = backup_dirs()["backup_dir"] or str(data_dir().parent / "backups")
    return Path(target) / "db"


def list_backups() -> list[dict]:
    """可以恢复的数据库备份，新的在前：{name, at（备份时间，服务器当地）, size_mb}。"""
    try:
        files = [f for f in backup_dir().iterdir() if f.is_file() and NAME_RE.match(f.name)]
    except OSError:
        return []
    out = []
    for f in files:
        y, mo, d, h, mi = NAME_RE.match(f.name).groups()
        out.append({"name": f.name, "at": f"{y}-{mo}-{d} {h}:{mi}", "size_mb": round(f.stat().st_size / 1048576, 1)})
    return sorted(out, key=lambda x: x["name"], reverse=True)


def _read_json(name: str) -> dict | None:
    try:
        return json.loads((data_dir() / name).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def status() -> dict | None:
    """最近一次恢复：{id, state: running/done/failed, started, at, file, safety_backup, by, by_id, message}。"""
    return _read_json(STATUS)


def pending() -> dict | None:
    """已经提交、计划任务还没开始处理的恢复请求。"""
    return _read_json(REQUEST)


def busy() -> bool:
    st = status()
    return pending() is not None or bool(st and st.get("state") == "running")


def request(name: str, user: User, by_name: str) -> str:
    """提交恢复请求并启动计划任务（只在 Windows 服务器上能用）。返回请求编号，页面用它对上结果。"""
    if not NAME_RE.match(name or "") or not (backup_dir() / name).is_file():
        raise ValueError("backup not found")
    if os.name != "nt":
        raise RuntimeError("only on the Windows server")
    if busy():
        raise RuntimeError("restore already running")
    rid = uuid.uuid4().hex
    f = data_dir() / REQUEST
    f.write_text(json.dumps({"id": rid, "file": name, "by": by_name, "by_id": user.id,
                             "at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(["schtasks", "/Run", "/TN", TASK], capture_output=True, timeout=30)  # noqa: S603,S607
    if r.returncode != 0:
        f.unlink(missing_ok=True)
        raise RuntimeError("restore task not found; run update.ps1 again")
    return rid


def audit_finished(db: Session) -> None:
    """恢复做完以后把结果补写进操作记录（只写一次，写完在 restore-status.json 里标 audited）。调用方 commit。"""
    st = status()
    if not st or st.get("state") not in ("done", "failed") or st.get("audited"):
        return
    by_id = st.get("by_id")
    if by_id is not None and db.get(User, by_id) is None:  # 恢复回去的数据里没有这个账号
        by_id = None
    audit.log(db, user_id=by_id, action="restore", entity="setting", entity_id="backup", new={
        "file": st.get("file"), "ok": st.get("state") == "done", "safety_backup": st.get("safety_backup"),
        "by": st.get("by"), "started": st.get("started"), "finished": st.get("at"), "message": st.get("message")})
    st["audited"] = True
    (data_dir() / STATUS).write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
