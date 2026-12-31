"""监控视频拓扑图：读、保存、历史版本、照片、译文。页面是静态程序 frontend/public/camera-app/（嵌在「拓扑图 → 监控视频拓扑图」里）。

看 = camera.view；保存 = camera.edit。保存是整份替换：base_version 不是最新版就 409，不会盖掉别人的修改。
页面每改一处就保存一次；同一个人连续的保存在历史版本里合成一条，留痕仍逐项记。
"""

import hashlib
import io
from datetime import timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit, camera_topology, permissions, translation_service, translator
from ..config import get_settings
from ..db import get_db
from ..models import CameraPhoto, CameraText, CameraTopology, CameraTopologyVersion, User, Worker, utcnow
from ..schemas import UTCDateTime
from ..security import camera_photo_url, get_current_user, verify_camera_photo_token
from . import transfers

router = APIRouter(prefix="/api/camera-topology", tags=["camera-topology"])
KEEP = 100  # 历史版本留多少条
MERGE = timedelta(minutes=10)  # 同一个人这么久之内的连续保存合成一条
AUDIT_ROWS = 300  # 一次改得更多（例如整份导入）就只记一条汇总
MAX_PHOTO = 15 * 1024 * 1024
THUMB = 320


class PhotoOut(BaseModel):
    width: int
    height: int
    url: str


class TopologyOut(BaseModel):
    version: int
    nodes: list[dict] | None
    device_max: int
    can_edit: bool
    can_export: bool
    can_import: bool
    user_id: int
    saved_at: UTCDateTime | None
    photos: dict[str, PhotoOut]
    texts: dict[str, dict[str, str]]


class TextIn(BaseModel):
    source_lang: str = Field(pattern="^(zh|sr|en)$")
    zh: str = Field(default="", max_length=2000)
    sr: str = Field(default="", max_length=2000)
    en: str = Field(default="", max_length=2000)


class SaveIn(BaseModel):
    base_version: int
    nodes: list[dict]
    device_max: int = Field(default=0, ge=0, le=99_999_999)
    separate: bool = False  # 导入、恢复历史版本：历史里单独一条，不和前后的修改合并
    texts: dict[str, TextIn] = Field(default_factory=dict, max_length=5000)  # 导入备份时带来的译文


class SavedOut(BaseModel):
    version: int
    saved_at: UTCDateTime


class VersionOut(BaseModel):
    version: int
    summary: dict
    saved_at: UTCDateTime
    saved_by: str


class TranslateIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


def viewer(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> permissions.Who:
    w = permissions.who(db, user)
    permissions.require(transfers.can_view(w, "camera"))
    return w


def editor(w: permissions.Who = Depends(viewer)) -> permissions.Who:
    permissions.require(w.has("camera.edit"))
    return w


def _photos(db: Session) -> dict[str, PhotoOut]:
    """所有照片，不只当前在用的：没保存的草稿、撤回、恢复历史版本会用到现在没引用的。"""
    return {p.id: PhotoOut(width=p.width, height=p.height, url=camera_photo_url(p.id, p.sha256)) for p in db.scalars(select(CameraPhoto))}


@router.get("", response_model=TopologyOut)
def read(w: permissions.Who = Depends(viewer), db: Session = Depends(get_db)):
    row = db.get(CameraTopology, 1)
    nodes = row.data["nodes"] if row else []
    texts = {t.source: {"zh": t.text_zh or "", "sr": t.text_sr or "", "en": t.text_en or "", "source_lang": t.source_lang}
             for t in db.scalars(select(CameraText).where(CameraText.translation_status == "done"))}
    return TopologyOut(version=row.version if row else 0, nodes=camera_topology.to_page(nodes) if row else None,
                       device_max=row.data.get("device_max", 0) if row else 0, can_edit=w.has("camera.edit"),
                       can_export=transfers.can_export(w, "camera"), can_import=transfers.can_import(w, "camera"), user_id=w.user.id,
                       saved_at=row.saved_at if row else None, photos=_photos(db), texts=texts)


@router.put("", response_model=SavedOut)
def save(body: SaveIn, w: permissions.Who = Depends(editor), db: Session = Depends(get_db)):
    if not camera_topology.valid(body.nodes):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "bad camera topology data")
    nodes = camera_topology.to_db(body.nodes)
    row = db.scalar(select(CameraTopology).where(CameraTopology.id == 1).with_for_update())
    if body.base_version != (row.version if row else 0):
        raise HTTPException(status.HTTP_409_CONFLICT, "camera topology was changed by someone else")
    used = camera_topology.photo_ids(nodes)
    if used - set(db.scalars(select(CameraPhoto.id))):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "camera topology photo is missing")
    changes, summary = camera_topology.diff(row.data["nodes"] if row else None, nodes)
    uid, now = w.user.id, utcnow()
    if row is None:
        row = CameraTopology(id=1, version=0, data={})
        db.add(row)
    device_max = max(body.device_max, row.data.get("device_max", 0))  # 用过的设备编号不再用
    row.version, row.data, row.saved_at, row.saved_by = row.version + 1, {"nodes": nodes, "device_max": device_max}, now, uid
    _history(db, row, summary, body.separate)
    _audit(db, uid, row.version, changes, summary)
    pending = _texts(db, nodes, body.texts)
    try:
        db.commit()
    except IntegrityError:  # 两个人同时存第一版
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "camera topology was changed by someone else")
    for tid in pending:
        translation_service.enqueue_camera_text(tid)
    return SavedOut(version=row.version, saved_at=row.saved_at)


def _history(db: Session, row: CameraTopology, summary: dict, separate: bool) -> None:
    last, before = [*db.scalars(select(CameraTopologyVersion).order_by(CameraTopologyVersion.version.desc()).limit(2)), None, None][:2]
    started = row.saved_at - MERGE if separate else row.saved_at
    if not separate and last and before and last.saved_by == row.saved_by:  # 第一版（导入的原始数据）永远单独留着
        t = last.started_at if last.started_at.tzinfo else last.started_at.replace(tzinfo=timezone.utc)
        if row.saved_at - t < MERGE:
            started = t
            summary = camera_topology.diff(before.data["nodes"], row.data["nodes"])[1]
            db.delete(last)
    db.add(CameraTopologyVersion(version=row.version, data=row.data, summary=summary, started_at=started,
                                 saved_at=row.saved_at, saved_by=row.saved_by))
    db.flush()
    old = db.scalars(select(CameraTopologyVersion.version).order_by(CameraTopologyVersion.version.desc()).offset(KEEP)).all()
    if old:
        db.execute(delete(CameraTopologyVersion).where(CameraTopologyVersion.version.in_(old)))


def _audit(db: Session, uid: int, version: int, changes: list[dict], summary: dict) -> None:
    if len(changes) > AUDIT_ROWS or not changes:
        audit.log(db, user_id=uid, action="import" if changes else "update", entity="camera_topology", entity_id=version,
                  new=summary or None, extra={"version": version})
        return
    for c in changes:
        audit.log(db, user_id=uid, action=c["action"], entity="camera_topology", entity_id=c["name"], field=c.get("field"),
                  old=c.get("old"), new=c.get("new"), extra={"version": version})


def _texts(db: Session, nodes: list[dict], given: dict[str, TextIn]) -> list[int]:
    """缺的译文登记成待翻译，返回要放进翻译队列的编号。已有的译文不动。"""
    have = {t.source: t for t in db.scalars(select(CameraText))}
    for source, t in given.items():
        if 0 < len(source) <= 500 and source not in have:
            have[source] = row = CameraText(source=source, source_lang=t.source_lang, text_zh=t.zh or None, text_sr=t.sr or None,
                                            text_en=t.en or None, translation_status="done" if t.zh and t.sr and t.en else "pending",
                                            translation_attempts=0)
            db.add(row)
    out = []
    for source, (lang, known, shared) in camera_topology.missing_texts(nodes).items():
        row = have.get(source)
        if row is None:
            row = CameraText(source=source, source_lang=lang, translation_status="pending", translation_attempts=0,
                             **{f"text_{l}": v or None for l, v in known.items()})
            db.add(row)
        if row.translation_status == "pending":
            row.shared = shared
            out.append(row)
    db.flush()
    return [r.id for r in out]


@router.get("/versions", response_model=list[VersionOut])
def versions(_: permissions.Who = Depends(viewer), db: Session = Depends(get_db)):
    v = CameraTopologyVersion
    rows = db.execute(select(v.version, v.summary, v.saved_at, User.username, Worker.name).outerjoin(User, User.id == v.saved_by)
                      .outerjoin(Worker, Worker.id == User.worker_id).order_by(v.version.desc()))
    return [VersionOut(version=n, summary=m, saved_at=at, saved_by=name or username or "") for n, m, at, username, name in rows]


@router.get("/versions/{version}")
def version_data(version: int, _: permissions.Who = Depends(viewer), db: Session = Depends(get_db)):
    row = db.get(CameraTopologyVersion, version)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return {"nodes": camera_topology.to_page(row.data["nodes"])}


@router.post("/translate")
def translate(body: TranslateIn, _: permissions.Who = Depends(editor)):
    """修改窗口里填了一种语言，当场给出另外两种（用系统的术语表和翻译接口），人确认后才保存。"""
    try:
        # 编辑框试译只传文字，无法区分短标签和备注。
        r = translation_service.translate_text(body.text)
    except translator.TranslationError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "translation is not available")
    return {"source_lang": r.source_lang, "zh": r.zh, "sr": r.sr, "en": r.en}


# ---------------- 照片 ----------------
@router.put("/photos/{pid}", response_model=PhotoOut)
def upload_photo(pid: str, file: UploadFile = File(...), w: permissions.Who = Depends(editor), db: Session = Depends(get_db)):
    if not camera_topology.PHOTO_ID.match(pid):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "bad camera topology data")
    raw = file.file.read(MAX_PHOTO + 1)
    if len(raw) > MAX_PHOTO:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "file too large")
    digest = hashlib.sha256(raw).hexdigest()
    row = db.get(CameraPhoto, pid)
    if row is None:
        try:
            with Image.open(io.BytesIO(raw)) as img:
                if img.format not in ("JPEG", "MPO"):
                    raise ValueError(img.format)
                width, height = img.size
                img.draft("RGB", (THUMB * 2, THUMB * 2))
                small = img.convert("RGB")
        except Exception:  # noqa: BLE001  Pillow 对坏文件会抛各种异常
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "not a supported image")
        small.thumbnail((THUMB, THUMB))
        rel = f"camera/{digest}.jpg"
        path = Path(get_settings().upload_dir) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        small.save(path.with_suffix(".thumb.jpg"), "JPEG", quality=82)
        row = CameraPhoto(id=pid, path=rel, sha256=digest, width=width, height=height, created_by=w.user.id)
        db.add(row)
        audit.log(db, user_id=w.user.id, action="create", entity="camera_photo", entity_id=pid, extra={"bytes": len(raw)})
        db.commit()
    elif row.sha256 != digest:
        raise HTTPException(status.HTTP_409_CONFLICT, "camera photo id is taken")
    return PhotoOut(width=row.width, height=row.height, url=camera_photo_url(pid, digest))


@router.get("/photos/{pid}", include_in_schema=False)
def photo(pid: str, t: str, thumb: bool = False, db: Session = Depends(get_db)):
    row = db.get(CameraPhoto, pid)
    if row is None or not verify_camera_photo_token(t, pid):
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    path = Path(get_settings().upload_dir) / row.path
    if thumb:
        path = path.with_suffix(".thumb.jpg")
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=43200", "X-Content-Type-Options": "nosniff"})
