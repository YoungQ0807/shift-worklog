"""设备资料库：图纸、说明书（用户 2026-12-15）。

- 文件存 upload_dir/docs/<设备 id>/<uuid>.<扩展名>，跟照片一起备份
- PDF / Word(.docx) / 文本：上传时抽出文字，按页分段（每段 ≤ CHUNK 字）存 equipment_doc_chunks，给 AI 问答按关键词查
- 图片、CAD 图纸、扫描版 PDF：只存文件（text_status = none），AI 读不了里面的内容（不做 OCR：服务器没有显卡，太慢）
"""

import re
import uuid
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import Equipment, EquipmentDoc, EquipmentDocChunk

MAX_BYTES = 200 * 1024 * 1024  # 一个文件最多 200 MB
CHUNK = 1500
MAX_CHARS = 2_000_000  # 一个文件最多存 200 万字文字（约 1000 页）
KINDS = ("manual", "drawing", "other")
# 能上传的文件；能抽文字的是 pdf / docx / txt
EXTS = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xls": "application/vnd.ms-excel",
    ".txt": "text/plain",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".dwg": "application/acad",
    ".dxf": "application/dxf",
    ".zip": "application/zip",
}


class DocError(ValueError):
    pass


def root() -> Path:
    return Path(get_settings().upload_dir)


def ext_of(filename: str) -> str:
    return Path(filename or "").suffix.lower()


def _clean(text: str) -> str:
    text = text.replace("\x00", "").replace("\r", "\n")
    text = re.sub(r"[ \t　]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n", text).strip()


def extract(src: Path, ext: str) -> tuple[list[tuple[int | None, str]], int | None]:
    """抽文字（从硬盘上的文件读，大文件不整个放进内存）：返回 ([(页码, 文字)], 页数)。读不出文字返回 ([], 页数)。出错抛异常。"""
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(src))
        pages, total = [], 0
        for i, p in enumerate(reader.pages, 1):
            if total >= MAX_CHARS:  # 字够多了，后面的页不再读（省时间）
                break
            try:
                t = _clean(p.extract_text() or "")
            except Exception:  # 个别页坏了，跳过
                t = ""
            if t:
                pages.append((i, t))
                total += len(t)
        return pages, len(reader.pages)
    if ext == ".docx":
        import docx

        d = docx.Document(str(src))
        parts = [p.text for p in d.paragraphs]
        for table in d.tables:
            for row in table.rows:
                parts.append(" | ".join(c.text.strip() for c in row.cells))
        t = _clean("\n".join(parts))
        return ([(None, t)] if t else []), None
    if ext == ".txt":
        with open(src, "rb") as f:
            data = f.read(MAX_CHARS * 4)
        for enc in ("utf-8-sig", "gb18030", "cp1250", "latin-1"):
            try:
                t = _clean(data.decode(enc))
                break
            except UnicodeDecodeError:
                continue
        return ([(None, t)] if t else []), None
    return [], None


def chunks(pages: list[tuple[int | None, str]]) -> list[tuple[int | None, str]]:
    """按页再切成 ≤ CHUNK 字的段，尽量在换行处断开。"""
    out, total = [], 0
    for page, text in pages:
        while text and total < MAX_CHARS:
            if len(text) <= CHUNK:
                piece, text = text, ""
            else:
                cut = text.rfind("\n", CHUNK // 2, CHUNK)
                cut = cut if cut > 0 else CHUNK
                piece, text = text[:cut], text[cut:].lstrip()
            out.append((page, piece))
            total += len(piece)
    return out


def save(db: Session, equipment: Equipment, *, title: str, kind: str, filename: str, stream: BinaryIO,
         user_id: int) -> EquipmentDoc:
    """一块一块存进文件（200 MB 也不占多少内存）、抽文字。不 commit。"""
    ext = ext_of(filename)
    if ext not in EXTS:
        raise DocError("unsupported file type")
    if kind not in KINDS:
        kind = "other"
    rel = Path("docs") / str(equipment.id) / f"{uuid.uuid4().hex}{ext}"
    path = root() / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    size = 0
    try:
        with open(path, "wb") as out:
            while block := stream.read(1024 * 1024):
                size += len(block)
                if size > MAX_BYTES:
                    raise DocError("file too large")
                out.write(block)
        if not size:
            raise DocError("empty file")
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    status, pages, parts = "none", None, []
    try:
        texts, pages = extract(path, ext)
        parts = chunks(texts)
        status = "ok" if parts else "none"
    except Exception:  # 文件坏了 / 加密的 PDF：照样保存文件
        status = "failed"
    doc = EquipmentDoc(equipment_id=equipment.id, title=(title or Path(filename).stem)[:200], kind=kind,
                       filename=Path(filename).name[:255], path=rel.as_posix(), content_type=EXTS[ext],
                       size=size, pages=pages, text_status=status,
                       text_chars=sum(len(t) for _, t in parts), created_by=user_id)
    db.add(doc)
    db.flush()
    for i, (page, text) in enumerate(parts):
        db.add(EquipmentDocChunk(doc_id=doc.id, page=page, seq=i, text=text))
    return doc


def file_path(doc: EquipmentDoc) -> Path:
    return root() / doc.path


# ---------------- 检索（AI 问答用） ----------------
def terms_of(query: str) -> list[str]:
    """把问题拆成关键词：按空格 / 标点切；中文长词再拆成两字词（「变频器过流」→ 变频、频器、器过、过流）。"""
    words = [w for w in re.split(r"[\s,，。；;:：、/()（）\"'“”?？!！]+", query or "") if w]
    out = []
    for w in words:
        out.append(w)
        if re.fullmatch(r"[一-鿿]{3,}", w):
            out += [w[i:i + 2] for i in range(len(w) - 1)]
    seen, res = set(), []
    for w in out:
        k = w.lower()
        if len(k) >= 2 and k not in seen:
            seen.add(k)
            res.append(w)
    return res[:12]


def search(db: Session, query: str, equipment_ids: list[int] | None, limit: int = 5) -> list[dict]:
    """按关键词找资料里的段落：命中的关键词越多越靠前。equipment_ids = None 不限设备（调用方已按车间限好）。"""
    terms = terms_of(query)
    if not terms:
        return []
    q = (select(EquipmentDocChunk, EquipmentDoc).join(EquipmentDoc, EquipmentDoc.id == EquipmentDocChunk.doc_id)
         .where(EquipmentDoc.is_active.is_(True), or_(*[EquipmentDocChunk.text.ilike(f"%{t}%") for t in terms])))
    if equipment_ids is not None:
        q = q.where(EquipmentDoc.equipment_id.in_(equipment_ids or [-1]))
    scored = []
    for chunk, doc in db.execute(q.limit(400)).all():
        low = chunk.text.lower()
        hits = [t for t in terms if t.lower() in low]
        scored.append((len(hits) + sum(low.count(t.lower()) for t in hits) * 0.1, chunk, doc, hits))
    scored.sort(key=lambda x: -x[0])
    out = []
    for _, chunk, doc, hits in scored[:limit]:
        low = chunk.text.lower()
        pos = min(low.find(h.lower()) for h in hits)
        start = max(0, pos - 300)
        out.append({"doc_id": doc.id, "doc": doc.title, "equipment_id": doc.equipment_id, "page": chunk.page,
                    "text": chunk.text[start:start + 900]})
    return out
