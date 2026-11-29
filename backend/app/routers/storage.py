"""「系统设置 → 存储与备份」（仅管理员）：备份位置、第二份备份、最近一次备份结果、立即备份；原图归档；服务器报警语言。"""

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import audit, storage_service
from ..db import get_db
from ..models import User
from ..security import require_admin

router = APIRouter(prefix="/api/storage", tags=["storage"])


class StorageIn(BaseModel):
    backup_dir: str = Field(default="", max_length=300)
    backup_copy_dir: str = Field(default="", max_length=300)
    archive_enabled: bool = False
    archive_months: int = Field(default=12, ge=1, le=120)
    archive_dir: str = Field(default="", max_length=300)
    alert_lang: Literal["zh", "sr", "en"] | None = None  # 服务器看门狗报警语言；不传 = 不改


class StorageOut(StorageIn):
    alert_lang: str
    default_backup_dir: str  # 没设置时用的目录
    status: dict | None  # 最近一次备份（backup.ps1 写的）
    archived: int  # 已归档的原图张数
    due: int  # 现在可以归档的张数
    windows: bool  # 服务器是不是 Windows（「立即备份」只在 Windows 上能用）


def _out(db: Session) -> StorageOut:
    import os

    return StorageOut(**storage_service.backup_dirs(), **storage_service.get_cfg(db), alert_lang=storage_service.alert_lang(),
                      default_backup_dir=str(storage_service.data_dir().parent / "backups"),
                      status=storage_service.backup_status(), **storage_service.archive_stats(db),
                      windows=os.name == "nt")


@router.get("", response_model=StorageOut)
def get_storage(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return _out(db)


class PathIn(BaseModel):
    path: str = Field(max_length=300)


@router.post("/check")
def check_path(body: PathIn, _: User = Depends(require_admin)):
    return storage_service.check_dir(body.path)


@router.put("", response_model=StorageOut)
def put_storage(body: StorageIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    for name in ("backup_dir", "backup_copy_dir", "archive_dir"):
        v = getattr(body, name).strip()
        if v:
            chk = storage_service.check_dir(v)
            if not chk["ok"]:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{name}: {chk['error']}")
    if body.archive_enabled and not body.archive_dir.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "archive_dir: empty path")
    main = Path(body.backup_dir.strip() or str(storage_service.data_dir().parent / "backups"))
    if body.backup_copy_dir.strip():
        cp = Path(body.backup_copy_dir.strip())
        if cp == main or main in cp.parents or cp in main.parents:  # 互相包含会无限复制
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "backup_copy_dir: must be outside backup_dir")
    old = storage_service.backup_dirs() | storage_service.get_cfg(db) | {"alert_lang": storage_service.alert_lang()}
    storage_service.set_backup_dirs(body.backup_dir, body.backup_copy_dir)
    storage_service.set_cfg(db, body.model_dump())
    if body.alert_lang:
        storage_service.set_alert_lang(body.alert_lang)
    new = storage_service.backup_dirs() | storage_service.get_cfg(db) | {"alert_lang": storage_service.alert_lang()}
    for k in new:
        if old.get(k) != new[k]:
            audit.log(db, user_id=admin.id, action="update", entity="setting", entity_id=storage_service.KEY,
                      field=k, old=old.get(k), new=new[k])
    db.commit()
    return _out(db)


@router.post("/backup-now", status_code=202)
def backup_now(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    try:
        storage_service.run_backup_now()
    except (RuntimeError, OSError) as e:
        raise HTTPException(status.HTTP_409_CONFLICT, f"backup: {e}") from e
    audit.log(db, user_id=admin.id, action="backup", entity="setting", entity_id=storage_service.KEY)
    db.commit()


@router.post("/archive-now")
def archive_now(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    r = storage_service.archive_originals(db)
    return r | storage_service.archive_stats(db)


# ---------------- 从备份恢复（app/restore_service.py、deploy/windows/restore.ps1）----------------
class BackupItem(BaseModel):
    name: str  # workrecord-20261122-0340.dump
    at: str  # 备份时间（服务器当地）
    size_mb: float


class RestoreOut(BaseModel):
    backups: list[BackupItem]
    backup_dir: str  # 在哪个目录里找的
    status: dict | None  # 最近一次恢复（restore.ps1 写的）
    pending: bool  # 已提交、计划任务还没开始
    windows: bool


class RestoreIn(BaseModel):
    file: str = Field(max_length=100)
    password: str = Field(max_length=200)  # 管理员重新输入自己的密码


def _restore_out(db: Session) -> RestoreOut:
    import os

    from .. import restore_service as rs

    rs.audit_finished(db)  # 恢复做完后第一次查看时，把结果补写进操作记录
    db.commit()
    return RestoreOut(backups=rs.list_backups(), backup_dir=str(rs.backup_dir()), status=rs.status(),
                      pending=rs.pending() is not None, windows=os.name == "nt")


@router.get("/restore", response_model=RestoreOut)
def get_restore(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return _restore_out(db)


@router.post("/restore", status_code=202)
def start_restore(body: RestoreIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """用某一天的备份整体覆盖现在的数据（恢复前脚本会先自动备份一次）。要重新输入管理员密码。"""
    from .. import restore_service as rs
    from ..security import verify_password

    if not verify_password(body.password, admin.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "wrong password")
    try:
        rid = rs.request(body.file, admin, admin.full_name or admin.username)
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"restore: {e}") from e
    except (RuntimeError, OSError) as e:
        raise HTTPException(status.HTTP_409_CONFLICT, f"restore: {e}") from e
    # 这条记录会随恢复被覆盖掉（操作记录也是数据库里的）；恢复完 audit_finished 会再补一条
    audit.log(db, user_id=admin.id, action="restore_request", entity="setting", entity_id="backup", new={"file": body.file})
    db.commit()
    return {"id": rid}
