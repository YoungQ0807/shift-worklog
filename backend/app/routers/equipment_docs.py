"""设备资料（图纸、说明书）：看 = 能看设备的人都能看；上传、下载、删除分别授权。"""

import threading
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, drawing_translate, knowledge, permissions, translation_service, translator
from ..db import get_db
from ..models import DrawingTranslation, Equipment, EquipmentDoc, User, utcnow
from ..schemas import UTCDateTime
from ..security import PREVIEW_SECONDS, get_current_user, preview_token, preview_user

router = APIRouter(prefix="/api/equipment", tags=["equipment"])


class DocOut(BaseModel):
    id: int
    equipment_id: int
    title: str
    title_zh: str | None = None
    title_en: str | None = None
    title_sr: str | None = None
    duplicate: bool = False
    kind: str
    filename: str
    content_type: str
    size: int
    pages: int | None
    text_status: str
    text_chars: int
    created_at: UTCDateTime
    can_delete: bool


class DocList(BaseModel):
    items: list[DocOut]
    can_upload: bool
    can_download: bool


def _can_download(w: permissions.Who, e: Equipment) -> bool:
    if e.department_id is None:  # 全厂共用设备
        return w.has("equipment.docs_download")
    return w.dept_ok("equipment.docs_download", e.department_id)


def _log_download(db: Session, user: User, d: EquipmentDoc, name: str, lang: str | None) -> None:
    audit.log(db, user_id=user.id, action="export", entity="equipment_doc", entity_id=d.id,
              extra={"equipment_id": d.equipment_id, "filename": name, "lang": lang})
    db.commit()


def _equipment(db: Session, eid: int) -> Equipment:
    e = db.get(Equipment, eid)
    if e is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "equipment not found")
    return e


def _out(d: EquipmentDoc, can: bool) -> DocOut:
    return DocOut(id=d.id, equipment_id=d.equipment_id, title=d.title, title_zh=d.title_zh, title_en=d.title_en, title_sr=d.title_sr, kind=d.kind, filename=d.filename,
                  content_type=d.content_type, size=d.size, pages=d.pages, text_status=d.text_status,
                  text_chars=d.text_chars, created_at=d.created_at, can_delete=can)


@router.get("/{eid}/docs", response_model=DocList)
def list_docs(eid: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    e = _equipment(db, eid)
    who = permissions.who(db, user)
    can = who.dept_ok("equipment.docs_upload", e.department_id)
    rows = db.scalars(select(EquipmentDoc).where(EquipmentDoc.equipment_id == eid, EquipmentDoc.is_active.is_(True))
                      .order_by(EquipmentDoc.kind, EquipmentDoc.title))
    return DocList(items=[_out(d, who.dept_ok("equipment.docs_delete", e.department_id)) for d in rows],
                   can_upload=can, can_download=_can_download(who, e))


Lang = Literal["en", "sr"]


class DocHit(BaseModel):
    lang: Lang | None
    page: int | None
    snippet: str


class DocMatch(BaseModel):
    doc_id: int
    name_match: bool
    total_pages_matched: int
    hits: list[DocHit]


class DocSearch(BaseModel):
    items: list[DocMatch]
    truncated: bool
    pending: bool = False  # 只查一份译文时：译文刚做好，文字还没存完


@router.get("/{eid}/docs/search", response_model=DocSearch)
def search_docs(eid: int, q: str, doc_id: int | None = None,
                lang: Literal["original", "en", "sr"] | None = None, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    _equipment(db, eid)
    if not 1 <= len(q.strip()) <= 100:
        raise HTTPException(422)
    if doc_id is not None:
        doc = db.get(EquipmentDoc, doc_id)
        if not doc or doc.equipment_id != eid or not doc.is_active:
            raise HTTPException(404)
    # 先看存完没有再查：反过来的话，中间正好存完会漏掉
    row = _translation(db, doc_id, lang) if doc_id is not None and lang in ("en", "sr") else None
    pending = bool(row and row.status == "done" and row.path and row.indexed_path != row.path)
    return knowledge.search_docs(db, eid, q, doc_id, lang) | {"pending": pending}


@router.post("/{eid}/docs", response_model=DocOut, status_code=201)
def upload_doc(eid: int, background: BackgroundTasks, file: UploadFile = File(...), title: str = Form(""), kind: str = Form("manual"),
                     db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    e = _equipment(db, eid)
    permissions.require(permissions.who(db, user).dept_ok("equipment.docs_upload", e.department_id),
                        "no permission to manage equipment documents")
    with knowledge.upload_lock(file.size):
        try:
            doc, duplicate = knowledge.save(db, e, title=title.strip(), kind=kind, filename=file.filename or "",
                                            stream=file.file, user_id=user.id)
            if not duplicate:
                audit.log(db, user_id=user.id, action="create", entity="equipment_doc", entity_id=doc.id,
                          extra={"equipment_id": e.id, "title": doc.title, "filename": doc.filename,
                                 "size": doc.size, "text_status": doc.text_status})
                drawing_translate.after_upload(db, doc)
            db.commit()
        except knowledge.DocError as err:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, str(err)) from err
    if doc.text_status == "pending":
        background.add_task(knowledge.index_pending, doc.id)
    if translation_service.missing_doc_titles(doc):
        background.add_task(translation_service.enqueue_doc, doc.id)
    result = _out(doc, permissions.who(db, user).dept_ok("equipment.docs_delete", e.department_id))
    result.duplicate = duplicate
    return result


def _previewable(db, doc_id, *, cad=False):
    doc = db.get(EquipmentDoc, doc_id)
    if not doc or not doc.is_active:
        raise HTTPException(404)
    if cad and doc.content_type not in knowledge.CAD_TYPES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "unsupported file type")
    if doc.content_type not in {
        "application/pdf", "image/png", "image/jpeg", "image/webp", *knowledge.CAD_TYPES
    } or not knowledge.file_path(doc).is_file():
        raise HTTPException(404)
    return doc


def _translation(db: Session, doc_id: int, lang: str) -> DrawingTranslation | None:
    return db.scalar(select(DrawingTranslation).where(DrawingTranslation.doc_id == doc_id, DrawingTranslation.lang == lang))


def _translated_file(db: Session, doc: EquipmentDoc, lang: str):
    row = _translation(db, doc.id, lang)
    path = knowledge.root() / row.path if row and row.path else None
    if path is None or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "file missing")
    return path, f"{doc.filename.rsplit('.', 1)[0]}.{lang}.pdf"


def _twin(db: Session, doc_id: int | None, page: int = 1) -> dict | None:
    """现成的外文版在哪（删掉了就当没有）。"""
    twin = db.get(EquipmentDoc, doc_id) if doc_id else None
    if twin is None or not twin.is_active:
        return None
    return {"id": twin.id, "title": twin.title, "title_zh": twin.title_zh, "title_en": twin.title_en, "title_sr": twin.title_sr,
            "filename": twin.filename, "page": page}


def _state(db: Session, doc_id: int, lang: str) -> dict:
    row = _translation(db, doc_id, lang)
    new = {"status": "new", "reason": None, "info": {}, "twin": None, "progress": None}
    if row is None:
        return new
    twin = _twin(db, row.info.get("twin"), row.info.get("page", 1))
    if row.status == "skipped" and row.info.get("twin") and twin is None:
        return new  # 那一份外文版已经删了：重新来
    info = {k: v for k, v in row.info.items() if k != "auto"}
    return {"status": row.status, "reason": row.reason, "info": info, "twin": twin,
            "progress": drawing_translate.progress(row)}


class TranslateIn(BaseModel):
    lang: Lang
    anyway: bool = False  # 已有外文版也照样翻译
    redo: bool = False  # 重新翻译，不用以前的译文


def _may_redo(db: Session, doc: EquipmentDoc, user: User) -> None:
    permissions.require(permissions.who(db, user).dept_ok("equipment.docs_upload", _equipment(db, doc.equipment_id).department_id),
                        "no permission to manage equipment documents")


@router.get("/docs/{doc_id}/translation")
def translation_state(doc_id: int, lang: Lang, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _previewable(db, doc_id)
    return _state(db, doc_id, lang)


@router.post("/docs/{doc_id}/translation")
def start_translation(doc_id: int, body: TranslateIn, background: BackgroundTasks, db: Session = Depends(get_db),
                      user: User = Depends(get_current_user)):
    """PDF 的译文：能看的人都能要（做一次大家共用）；重新翻译要有上传资料的权限。"""
    doc = _previewable(db, doc_id)
    if doc.content_type != "application/pdf":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "unsupported file type")
    if body.redo:
        _may_redo(db, doc, user)
    with drawing_translate.queue_lock:
        lost = _state(db, doc_id, body.lang)["status"] == "new"
        row = drawing_translate.ask(db, doc, body.lang, anyway=body.anyway, redo=body.redo)
        if lost and row.status == "skipped":
            row.status, row.attempts = "pending", 0
        if row.status == "pending":
            audit.log(db, user_id=user.id, action="update", entity="equipment_doc", entity_id=doc.id, field="translation",
                      new=body.lang, extra={"equipment_id": doc.equipment_id, "title": doc.title, "redo": body.redo})
            background.add_task(drawing_translate.kick)
        db.commit()
        return _state(db, doc_id, body.lang)


CadText = Annotated[str, StringConstraints(min_length=1, max_length=drawing_translate.MAX_TEXT)]
NearText = Annotated[str, StringConstraints(max_length=300)]


class CadIndexIn(BaseModel):
    # 比翻译的上限长：长的技术说明不翻译，但要能搜
    items: list[tuple[Annotated[str, StringConstraints(min_length=1, max_length=20000)], NearText]] = Field(max_length=50000)


_cad_locks = [threading.Lock() for _ in range(64)]


@router.put("/docs/{doc_id}/cad-text")
def save_cad_text(doc_id: int, body: CadIndexIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """浏览器读到的全部图中文字（含编号）。译文只用服务器已有的。"""
    uid = user.id
    db.rollback()  # 等另一个浏览器提交时不占连接
    items = list(dict.fromkeys(body.items))
    with _cad_locks[doc_id % len(_cad_locks)]:
        doc = _previewable(db, doc_id, cad=True)
        first = doc.text_status == "unread"
        langs = knowledge.index_cad(db, doc, items)
        if first:
            audit.log(db, user_id=uid, action="update", entity="equipment_doc", entity_id=doc_id, field="cad_text",
                      new=doc.text_status, extra={"texts": len(items)})
        db.commit()
        return {"text_status": doc.text_status, "langs": langs}


class CadTextsIn(TranslateIn):
    items: list[tuple[CadText, NearText]]
    first: bool = False  # 第一次来要（查重、排队）；之后只是问好了没有


@router.post("/docs/{doc_id}/texts")
def translate_cad_texts(doc_id: int, body: CadTextsIn, background: BackgroundTasks, db: Session = Depends(get_db),
                        user: User = Depends(get_current_user)):
    """DXF / DWG：浏览器取出图上的文字来要译文。results 和 items 一一对应：[状态, 译文, 短译文]。"""
    doc = _previewable(db, doc_id, cad=True)
    if len(body.items) > drawing_translate.MAX_CAD_TEXTS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "too many texts in the drawing")
    if body.redo:
        _may_redo(db, doc, user)
    if body.first:
        if not body.anyway and not body.redo and (twin := drawing_translate.twin_by_name(db, doc, body.lang)):
            return {"twin": _twin(db, twin.id), "results": [], "error": None}
        if not translator.is_configured():
            return {"twin": None, "results": [], "error": "config"}
        if body.items:
            db.rollback()
            drawing_translate.request(body.lang, body.items, redo=body.redo)
            drawing_translate.ai_down = False
            audit.log(db, user_id=user.id, action="update", entity="equipment_doc", entity_id=doc_id, field="translation",
                      new=body.lang, extra={"texts": len(body.items), "redo": body.redo})
            db.commit()
            background.add_task(drawing_translate.kick, texts=True)
    rows = drawing_translate.fetch(db, body.lang, body.items)
    results = [[r.status, r.full, r.short] if (r := rows.get(i)) else ["failed", "", ""] for i in body.items]
    waiting = any(r[0] == "pending" for r in results)
    return {"twin": None, "results": results, "error": "ai" if waiting and drawing_translate.ai_down else None}


@router.post("/docs/{doc_id}/preview")
def start_preview(doc_id: int, request: Request, response: Response, lang: Lang | None = None, tab: bool = False, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    """tab = 在新标签页打开：那里能直接另存，和下载一样核对权限、留痕。"""
    doc = _previewable(db, doc_id)
    if tab:
        permissions.require(_can_download(permissions.who(db, user), _equipment(db, doc.equipment_id)))
    name = _translated_file(db, doc, lang)[1] if lang else doc.filename
    if tab:
        _log_download(db, user, doc, name, lang)
    path = f"/api/equipment/docs/{doc_id}/preview"
    response.set_cookie("doc_preview", preview_token(user.id, doc_id), path=path, httponly=True,
                        secure=request.url.scheme == "https", samesite="strict", max_age=PREVIEW_SECONDS)
    response.headers["Cache-Control"] = "no-store"
    return {"url": path + (f"?lang={lang}" if lang else ""),
            "can_download": _can_download(permissions.who(db, user), _equipment(db, doc.equipment_id))}


@router.api_route("/docs/{doc_id}/preview", methods=["GET", "HEAD"], include_in_schema=False)
def preview_doc(doc_id: int, request: Request, lang: Lang | None = None, db: Session = Depends(get_db)):
    preview_user(request.cookies.get("doc_preview", ""), doc_id, db)
    doc = _previewable(db, doc_id)
    path, name = _translated_file(db, doc, lang) if lang else (knowledge.file_path(doc), doc.filename)
    return FileResponse(path, filename=name, media_type=doc.content_type,
                        content_disposition_type="inline", headers={
                            "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
                            "X-Frame-Options": "SAMEORIGIN", "Referrer-Policy": "no-referrer",
                        })


@router.get("/docs/{doc_id}/file", include_in_schema=False)
def download_doc(doc_id: int, lang: Lang | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    d = db.get(EquipmentDoc, doc_id)
    if d is None or not d.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    permissions.require(_can_download(permissions.who(db, user), _equipment(db, d.equipment_id)))
    path, name = _translated_file(db, d, lang) if lang else (knowledge.file_path(d), d.filename)
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "file missing")
    _log_download(db, user, d, name, lang)
    return FileResponse(path, media_type="application/pdf" if lang else d.content_type, filename=name,
                        headers={"Cache-Control": "private, no-cache"})


@router.delete("/docs/{doc_id}", status_code=204)
def delete_doc(doc_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """软删除：文件留在硬盘上（备份里也有），AI 不再查它。"""
    d = db.get(EquipmentDoc, doc_id)
    if d is None or not d.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    e = _equipment(db, d.equipment_id)
    permissions.require(permissions.who(db, user).dept_ok("equipment.docs_delete", e.department_id),
                        "no permission to manage equipment documents")
    d.is_active, d.deleted_by, d.deleted_at = False, user.id, utcnow()
    audit.log(db, user_id=user.id, action="delete", entity="equipment_doc", entity_id=d.id,
              extra={"equipment_id": e.id, "title": d.title})
    db.commit()
