from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import User

ALGORITHM = "HS256"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except ValueError:
        return False


def create_token(user: User) -> str:
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(hours=s.access_token_hours)
    return jwt.encode({"sub": str(user.id), "exp": exp}, s.secret_key, algorithm=ALGORITHM)


# 必须先改密码的账号，只能访问这些（看自己、改密码、登录后加载的班组列表）
ALLOWED_BEFORE_CHANGE = ("/api/auth/me", "/api/auth/change-password", "/api/teams")


def get_current_user(request: Request, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    err = HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token",
                        headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = jwt.decode(token, get_settings().secret_key, algorithms=[ALGORITHM])
        uid = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise err
    user = db.get(User, uid)
    if user is None or not user.is_active:
        raise err
    if user.must_change_password and request.url.path not in ALLOWED_BEFORE_CHANGE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "password change required")
    user.acting_header = request.headers.get("X-Department")  # 厂部 / 车间管理员正在看的班组（permissions.who）
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "admin only")
    return user


# ---- 图片地址签名：<img src> 带不了 Authorization 头，所以给每个文件一个限时签名 ----
FILE_TOKEN_HOURS = 12


def file_token(att_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=FILE_TOKEN_HOURS)
    return jwt.encode({"att": att_id, "exp": exp}, get_settings().secret_key + ":file",
                      algorithm=ALGORITHM)


def verify_file_token(token: str, att_id: int) -> bool:
    try:
        payload = jwt.decode(token, get_settings().secret_key + ":file", algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return False
    return payload.get("att") == att_id


def avatar_token(worker_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=FILE_TOKEN_HOURS)
    return jwt.encode({"w": worker_id, "exp": exp}, get_settings().secret_key + ":avatar", algorithm=ALGORITHM)


def verify_avatar_token(token: str, worker_id: int) -> bool:
    try:
        payload = jwt.decode(token, get_settings().secret_key + ":avatar", algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return False
    return payload.get("w") == worker_id


def avatar_url(worker_id: int, avatar_path: str) -> str:
    # v= 用文件名做版本号：换了头像地址就变，浏览器和离线缓存不会显示旧头像
    version = avatar_path.rsplit("/", 1)[-1].split(".")[0][:12]
    return f"/api/workers/{worker_id}/avatar?v={version}&t={avatar_token(worker_id)}"


# Spare photos use a separate signing audience; an avatar token cannot access one.
def spare_photo_token(spare_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=FILE_TOKEN_HOURS)
    return jwt.encode({"spare": spare_id, "exp": exp}, get_settings().secret_key + ":spare-photo", algorithm=ALGORITHM)


def verify_spare_photo_token(token: str, spare_id: int) -> bool:
    try:
        value = jwt.decode(token, get_settings().secret_key + ":spare-photo", algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return False
    return value.get("spare") == spare_id


# 设备部件的图片：同样单独的签名用途
def part_photo_token(part_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=FILE_TOKEN_HOURS)
    return jwt.encode({"part": part_id, "exp": exp}, get_settings().secret_key + ":part-photo", algorithm=ALGORITHM)


def verify_part_photo_token(token: str, part_id: int) -> bool:
    try:
        value = jwt.decode(token, get_settings().secret_key + ":part-photo", algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return False
    return value.get("part") == part_id


def part_photo_url(equipment_id: int, part_id: int, path: str) -> str:
    version = path.rsplit("/", 1)[-1].split(".")[0][:12]
    return f"/api/equipment/{equipment_id}/parts/{part_id}/photo?v={version}&t={part_photo_token(part_id)}"


def spare_photo_url(spare_id: int, path: str) -> str:
    version = path.rsplit("/", 1)[-1].split(".")[0][:12]
    return f"/api/spares/{spare_id}/photo?v={version}&t={spare_photo_token(spare_id)}"


# 监控视频拓扑图的照片：同样单独的签名用途
def camera_photo_url(photo_id: str, digest: str) -> str:
    # 到期时间按半天取整：同一张照片的地址半天内不变，浏览器缓存才用得上
    half = 12 * 3600
    exp = (int(datetime.now(timezone.utc).timestamp()) // half + 2) * half
    token = jwt.encode({"camera": photo_id, "exp": exp}, get_settings().secret_key + ":camera-photo", algorithm=ALGORITHM)
    return f"/api/camera-topology/photos/{photo_id}?v={digest[:12]}&t={token}"


def verify_camera_photo_token(token: str, photo_id: str) -> bool:
    try:
        value = jwt.decode(token, get_settings().secret_key + ":camera-photo", algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return False
    return value.get("camera") == photo_id


# 意见反馈的截图：同样单独的签名用途
def feedback_photo_url(photo_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=FILE_TOKEN_HOURS)
    token = jwt.encode({"feedback": photo_id, "exp": exp}, get_settings().secret_key + ":feedback-photo", algorithm=ALGORITHM)
    return f"/api/feedback/photos/{photo_id}?t={token}"


def verify_feedback_photo_token(token: str, photo_id: int) -> bool:
    try:
        value = jwt.decode(token, get_settings().secret_key + ":feedback-photo", algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return False
    return value.get("feedback") == photo_id


# 浏览器内置阅读器无法加 Authorization。只签发指定文档的短期预览凭据。
PREVIEW_SECONDS = 1800


def preview_token(user_id: int, doc_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(seconds=PREVIEW_SECONDS)
    return jwt.encode({"uid": user_id, "doc": doc_id, "exp": exp},
                      get_settings().secret_key + ":equipment-preview", algorithm=ALGORITHM)


def preview_user(token: str, doc_id: int, db: Session) -> User:
    try:
        data = jwt.decode(token, get_settings().secret_key + ":equipment-preview",
                          algorithms=[ALGORITHM], options={"require": ["exp", "uid", "doc"]})
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid token") from None
    user = db.get(User, data["uid"]) if data["doc"] == doc_id else None
    if not user or not user.is_active or user.must_change_password:
        raise HTTPException(401, "invalid token")
    return user


def exam_image_url(path: str, digest: str, user_id: int, dept: int | None = None) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=FILE_TOKEN_HOURS)
    token = jwt.encode({"path": path, "image": digest, "uid": user_id, "dept": dept, "exp": exp},
                       get_settings().secret_key + ":exam-image", algorithm=ALGORITHM)
    return f"/api/exams/{path}/image?t={token}"


def exam_image_claims(token: str, path: str) -> dict:
    try:
        claims = jwt.decode(token, get_settings().secret_key + ":exam-image", algorithms=[ALGORITHM],
                            options={"require": ["path", "image", "uid", "exp"]})
        if claims["path"] == path:
            return claims
    except jwt.PyJWTError:
        pass
    raise HTTPException(404, "exam not found")
