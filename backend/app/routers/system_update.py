"""「系统设置 → 系统更新」（仅系统管理员）：检查新版本、在网页上更新（app/update_service.py、deploy/windows/update.ps1）。"""

import os
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, update_service as us
from ..db import get_db
from ..models import SystemUpdate, User
from ..schemas import UTCDateTime
from ..security import require_admin, verify_password

router = APIRouter(prefix="/api/system-update", tags=["system-update"])


class Version(BaseModel):
    sha: str
    date: str


class TokenIn(BaseModel):
    token: SecretStr = Field(max_length=300)


class TokenInfo(BaseModel):
    set: bool
    source: Literal["db", "env"] | None
    hint: str
    expires: str | None


class UpdateOut(BaseModel):
    current: Version | None  # None = 不知道（不是从 GitHub 的 ZIP 装的）
    status: dict | None  # 最近一次更新（update.ps1 写的）
    pending: bool  # 已提交、计划任务还没开始
    stuck: bool  # 提交 60 秒后计划任务还没启动
    windows: bool
    token: TokenInfo


class Commit(BaseModel):
    title: str
    date: str


class CheckOut(BaseModel):
    latest: Version
    newer: bool
    commits: list[Commit]


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sha: str
    version_date: str | None
    from_sha: str | None  # None = 第一条记录，不知道之前是哪个版本
    installed_at: UTCDateTime
    by_name: str | None  # None = 在服务器上更新的
    commits: list[Commit] | None  # None = 还没取到


class UpdateIn(BaseModel):
    sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    password: str = Field(max_length=200)  # 管理员重新输入自己的密码


@router.get("", response_model=UpdateOut)
def get_update(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    us.sync_history(db)
    return UpdateOut(current=us.current(), status=us.status(), pending=us.pending(), stuck=us.stuck(),
                     windows=os.name == "nt", token=us.token_info(db))


class TokenRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def handle(request):
            try:
                return await original(request)
            except RequestValidationError:
                # 默认 422 的 input 可能包含整个请求体。
                return JSONResponse(status_code=422, content={"detail": "invalid token input"})
        return handle


def put_token(body: TokenIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user_id = admin.id
    db.rollback()  # 先归还鉴权用的连接
    token = body.token.get_secret_value().strip()
    try:
        us.save_token(db, token)
    except RuntimeError as e:
        code = status.HTTP_502_BAD_GATEWAY if str(e).startswith("cannot reach") else status.HTTP_400_BAD_REQUEST
        raise HTTPException(code, f"update: {e}") from None
    audit.log(db, user_id=user_id, action="system_update_token", entity="setting", entity_id="update",
              new={"token": "changed" if token else "cleared"})
    info = us.token_info(db)
    db.commit()
    return info


router.add_api_route("/token", put_token, methods=["PUT"], response_model=TokenInfo, route_class_override=TokenRoute)


@router.get("/history", response_model=list[HistoryOut])
def history(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """装过的每个版本和改了什么，新的在前。"""
    us.sync_history(db)
    return db.scalars(select(SystemUpdate).order_by(SystemUpdate.id.desc())).all()


@router.post("/history/{update_id}/commits", response_model=HistoryOut)
def fetch_history_commits(update_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """更新后没连上 GitHub、没取到更新内容时，再取一次。"""
    row = db.get(SystemUpdate, update_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "update: record not found")
    if row.commits is None:
        try:
            us.fetch_commits(db, row)
        except RuntimeError as e:
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"update: {e}") from e
    return row


@router.post("/check", response_model=CheckOut)
def check_update(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    db.rollback()
    try:
        return us.check()
    except RuntimeError as e:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"update: {e}") from e


@router.post("", status_code=202)
def start_update(body: UpdateIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if not verify_password(body.password, admin.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "wrong password")
    db.close()  # 管理员信息已加载，等待网络和计划任务时不占连接
    try:
        rid = us.request(body.sha, admin, admin.full_name or admin.username)
    except (RuntimeError, OSError) as e:
        raise HTTPException(status.HTTP_409_CONFLICT, f"update: {e}") from e
    audit.log(db, user_id=admin.id, action="system_update_request", entity="setting", entity_id="update", new={"sha": body.sha})
    db.commit()
    return {"id": rid}
