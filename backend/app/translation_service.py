"""把翻译结果写回任务：录入后在后台翻译，不阻塞录入；失败的由定时任务重试。

每条任务有三段需要翻译的文字：content（内容）、leftover（遗留问题）、discard_reason（废弃原因）。
各自记录原文语言；人工校对过的译文（manual_fields）不会被机器翻译覆盖。
"""

import logging
import queue
import threading
from collections.abc import Callable

import httpx
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from . import audit, equipment_parts, llm_config, task_equipment, translations, translator
from .config import get_settings
from .db import SessionLocal, begin_sqlite_write
from .drawing_pdf import CJK
from .models import CameraText, Equipment, EquipmentDoc, EquipmentPart, ExperienceCard, Feedback, GlossaryTerm, Project, SparePart, Task, TaskEquipment, Translation, utcnow
from .wincc import texts as screen_texts

log = logging.getLogger("translation")

LANGS = translator.LANGS
# 字段 → 记录原文语言的列
FIELDS = {"content": "source_lang", "leftover": "leftover_source_lang", "discard_reason": "discard_reason_lang"}

# 测试时替换成 MockTransport 的 client
client_factory: Callable[[], httpx.Client] = lambda: httpx.Client(timeout=get_settings().translate_timeout)

_running: set[int] = set()
_lock = threading.Lock()


def load_glossary(db: Session) -> list[translator.GlossaryEntry]:
    rows = db.scalars(select(GlossaryTerm).order_by(GlossaryTerm.id)).all()
    return [translator.GlossaryEntry(r.zh, r.sr, r.en) for r in rows]


def source_text(task: Task, field: str) -> tuple[str | None, str | None]:
    lang = getattr(task, FIELDS[field])
    if not lang:
        return None, None
    return lang, getattr(task, f"{field}_{lang}")


def needs_translation(task: Task, field: str) -> bool:
    lang, text = source_text(task, field)
    if not text:
        return False
    manual = set(task.manual_fields or [])
    return any(not getattr(task, f"{field}_{l}") and f"{field}_{l}" not in manual
               for l in LANGS if l != lang)


def _unclassified(db: Session, task: Task) -> list:
    """还没判断过部件 / 故障类别的设备（人填过、模型判断过的不算）。"""
    if task.status == "discarded":
        return []
    return list(db.scalars(select(TaskEquipment).where(
        TaskEquipment.task_id == task.id, TaskEquipment.classify_source.is_(None)).order_by(TaskEquipment.position)))


def needs_classify(db: Session, task: Task) -> bool:
    """有设备还没判断过部件 / 故障类别：不用翻译时也单独让模型判断一次。"""
    return bool(_unclassified(db, task))


def _classify_request(db: Session, task: Task, rows: list) -> dict | None:
    """给模型的 classify：每台设备的部件，能填故障类别的设备再给类别。没什么可判断的设备直接标「判断过」。"""
    devices = []
    names = {e.id: e for e in db.scalars(select(Equipment).where(Equipment.id.in_([r.equipment_id for r in rows])))}
    for r in rows:
        parts = db.scalars(equipment_parts.parts_query().where(
            EquipmentPart.equipment_id == r.equipment_id, EquipmentPart.is_active.is_(True)))
        device = {"id": r.equipment_id, "parts": [{"id": p.id, "names": equipment_parts.names(p)} for p in parts]}
        e = names.get(r.equipment_id)
        if e is not None:
            device["name"] = " ".join(x for x in (e.code, e.name_zh or e.name_en or e.name_sr) if x)
        if task_equipment.category_allowed(task.kind, r.result):
            device["fault_categories"] = list(equipment_parts.CATEGORIES)
        if device["parts"] or "fault_categories" in device:
            devices.append(device)
        else:
            r.classify_source = "ai"  # 这台设备没有部件、也不能填类别：没什么可判断的，不调接口
    return {"devices": devices} if devices else None


def pending_fields(task: Task) -> list[str]:
    return [f for f in FIELDS if needs_translation(task, f)]


def refresh_status(task: Task) -> None:
    """根据各字段是否还缺译文，更新任务的翻译状态。"""
    if not pending_fields(task):
        task.translation_status = "done"
        task.translation_error = None
        task.translation_attempts = 0
    elif task.translation_status == "done":
        task.translation_status = "pending"


def mark_text_changed(task: Task, field: str, retranslate: bool = True) -> None:
    """原文改动后调用。retranslate=True：清掉旧译文（含人工校对的）等待重新翻译。"""
    if retranslate:
        lang = getattr(task, FIELDS[field])
        task.manual_fields = [m for m in (task.manual_fields or []) if not m.startswith(field + "_")]
        for l in LANGS:
            if l != lang:
                setattr(task, f"{field}_{l}", None)
    task.translation_attempts = 0
    task.translation_error = None
    refresh_status(task)


def _apply(db: Session, task: Task, field: str, src_text: str, result: translator.Translation) -> None:
    manual = set(task.manual_fields or [])
    old_lang = getattr(task, FIELDS[field])
    detected = old_lang if f"{field}_{result.source_lang}" in manual else result.source_lang
    new = {FIELDS[field]: detected}
    for l in LANGS:
        col = f"{field}_{l}"
        if l == detected:
            new[col] = src_text  # 原文原样保留（模型判断的语言可能和录入时界面语言不同）
        elif col in manual and l != old_lang:
            continue  # 人工校对过的不覆盖
        else:
            new[col] = result.get(l)
    for k, v in new.items():
        setattr(task, k, v)
    audit.log(db, user_id=None, action="translate", entity="task", entity_id=task.id, field=field,
              new={k: v for k, v in new.items()}, extra={"detected": result.source_lang, "recorded": old_lang})


def translate_task(task_id: int) -> str:
    """翻译一条任务缺的译文。返回最终状态。可在后台线程里调用。"""
    with _lock:
        if task_id in _running:
            return "running"
        _running.add(task_id)
    try:
        return _translate_task(task_id)
    finally:
        with _lock:
            _running.discard(task_id)


def _translate_task(task_id: int) -> str:
    s = get_settings()
    with SessionLocal() as db:
        task = db.get(Task, task_id)
        if task is None:
            return "missing"
        fields = pending_fields(task)
        # 译文都有了、但还没判断部件 / 故障分类（例如后来才关联设备）：拿原文单独判断一次，只存分类不动译文
        classify_only = not fields and needs_classify(db, task)
        if not fields and not classify_only:
            refresh_status(task)
            db.commit()
            return task.translation_status
        if not translator.is_configured():
            return task.translation_status  # 没配 Key：保持「待翻译」
        glossary = load_glossary(db)
        jobs = [(f, *source_text(task, f)) for f in (fields or ["content"])]
        kind = task.kind
        classify_field = "content" if "content" in fields or classify_only else "leftover"
        classify = None
        if classify_only or classify_field in fields:
            pending = _unclassified(db, task)
            classify = _classify_request(db, task, pending) if pending else None
        if classify_only and classify is None:
            db.commit()
            return task.translation_status
        db.commit()
        db.rollback()  # 调接口期间不占着数据库事务

    results, error = {}, None
    with client_factory() as client:
        for field, lang, text in jobs:
            try:
                options = {"classify": classify} if classify and field == classify_field else {}
                results[field] = (text, translator.translate(text, glossary, client=client, **options))
            except translator.TranslationError as e:
                error = str(e)
                log.warning("translate task %s %s failed: %s", task_id, field, e)

    with SessionLocal() as db:
        begin_sqlite_write(db)
        task = db.get(Task, task_id, with_for_update=True)
        if task is None:
            return "missing"
        for field, (text, result) in results.items():
            # 翻译期间原文被改过 → 这次结果作废，等下一轮
            if source_text(task, field)[1] != text:
                continue
            if field in fields:
                _apply(db, task, field, text, result)
            if classify and field == classify_field and task.kind == kind:
                _apply_classification(db, task, classify, result)
        if error:
            task.translation_attempts = (task.translation_attempts or 0) + 1
            task.translation_error = error[:1000]
            task.translation_status = "failed" if task.translation_attempts >= s.translate_max_attempts else "pending"
        refresh_status(task)
        db.commit()
        return task.translation_status


def _apply_classification(db: Session, task: Task, classify: dict, result: translator.Translation) -> None:
    """把模型猜的部件 / 类别写到还没判断过的设备上（期间人工填了的、设备去掉了的跳过）。"""
    asked = {d["id"] for d in classify["devices"]}
    rows = [r for r in _unclassified(db, task) if r.equipment_id in asked]
    if not rows:
        return
    everything = task_equipment.rows(db, [task])[task.id]
    before = task_equipment.snapshot(everything)
    for r in rows:
        part_id, category = result.devices.get(r.equipment_id, (None, None))
        part = db.get(EquipmentPart, part_id, with_for_update=True) if part_id else None
        r.equipment_part_id = part.id if part and part.is_active and part.equipment_id == r.equipment_id else None
        r.fault_category = category if task_equipment.category_allowed(task.kind, r.result) else None
        r.classify_source = "ai"
    after = task_equipment.snapshot(everything)
    if before != after:
        audit.log(db, user_id=None, action="translate", entity="task", entity_id=task.id,
                  field="devices", old=before, new=after)


# ---------------- 翻译队列 ----------------
# 录入 / 修改后把任务放进队列，由后台线程翻译：请求立即返回、不占数据库连接，
# 同时调用翻译接口的数量也有上限（WORKERS 个）。没有启动后台线程时（如测试）直接当场翻译。
WORKERS = 2
_queue: "queue.Queue[int | tuple[str, int] | None]" = queue.Queue()
_queued: set[int] = set()
_spare_queued: set[int] = set()
_spare_running: set[int] = set()
_threads: list[threading.Thread] = []


# ---------------- 名称（班组、角色、系统名称……）----------------
def translate_text(text: str, *, shared: bool = False, sync: bool = False) -> translator.Translation:
    """只有名称、短标签显式共用译文。整段录入和临时试译不查不存。"""
    shared = shared and translations.eligible(text)
    text = text.strip()
    with SessionLocal() as db:
        glossary = load_glossary(db)
        if shared:
            hit = translations.lookup(db, [text], glossary=glossary).get(text)
            if hit and all(hit.values()):
                original = translator.to_latin(text)
                src = next((k for k in LANGS if hit[k].casefold() == original.casefold()),
                           "zh" if CJK.search(text) else "en")
                return translator.Translation(source_lang=src, **(hit | {src: original if src == "sr" else text}))
    if not translator.is_configured():
        raise translator.TranslationError("translation not configured")
    with client_factory() as client:
        # 页面同步等待名称时只尝试一次，思考模式也给保存留出时间。
        options = {}
        if sync:
            cfg = llm_config.current()
            thinking = llm_config.thinking_enabled(cfg.use("translate")[1])
            options = {"cfg": cfg, "timeout": 120 if thinking else min(120, get_settings().translate_timeout),
                       "retries": 0}
        result = translator.translate(text, glossary, client=client, **options)
    if shared:
        with SessionLocal.begin() as db:
            translations.remember(db, text, {k: result.get(k) for k in LANGS})
    return result


def fit(text: str, n: int) -> str:
    """限制长度：超出时在词边界截断（不在单词中间断开）。"""
    text = text.strip()
    if len(text) <= n:
        return text
    cut = text[:n]
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > n // 2 else cut).rstrip(" ,.;:-(")


def fill_names(names: dict[str, str]) -> dict[str, str]:
    """{zh, sr, en} 只填了一部分时，空的用翻译补上；没配翻译或翻译失败，就用填了的那个（以后可以手动改）。"""
    names = {l: (names.get(l) or "").strip() for l in LANGS}
    filled = [l for l in LANGS if names[l]]
    if not filled or len(filled) == len(LANGS):
        return names
    src = names[filled[0]]
    try:
        tr = translate_text(src, shared=True, sync=True)
    except translator.TranslationError as e:
        log.info("name translation skipped: %s", e)
        tr = None
    for l in LANGS:
        if not names[l]:
            names[l] = (tr.get(l) if tr else "") or src
    return names


# ---------------- 项目名称 ----------------
def _fill_translations(row, field, lang_col, src, result):
    """保留回读时已有的译文。模型判定的原文列已有校对时也保留原来的原文列。"""
    old = getattr(row, lang_col)
    detected = result.source_lang
    if getattr(row, f"{field}_{detected}"):
        detected = old
    new = {lang_col: detected}
    for lang in LANGS:
        col = f"{field}_{lang}"
        if lang == old or not getattr(row, col):
            new[col] = src if lang == detected else result.get(lang)
    return new


def translate_project(project_id: int) -> str:
    """翻译项目名称缺的语言（和任务一样：原文原样保留，原文语言以模型判断为准）。"""
    with SessionLocal() as db:
        p = db.get(Project, project_id)
        if p is None:
            return "missing"
        src = getattr(p, f"name_{p.source_lang}")
        if all(getattr(p, f"name_{l}") for l in LANGS) or not src:
            p.translation_status = "done"
            db.commit()
            return "done"
    try:
        r = translate_text(src, shared=True)
    except translator.TranslationError as e:
        if translator.is_configured():
            log.warning("translate project %s failed: %s", project_id, e)
        return "pending"
    with SessionLocal() as db:
        begin_sqlite_write(db)
        p = db.get(Project, project_id, with_for_update=True)
        if p is None or getattr(p, f"name_{p.source_lang}") != src:
            return "stale"  # 翻译期间名称被改过
        new = _fill_translations(p, "name", "source_lang", src, r)
        for k, v in new.items():
            setattr(p, k, v)
        p.translation_status = "done"
        audit.log(db, user_id=None, action="translate", entity="project", entity_id=p.id, field="name", new=new)
        db.commit()
        return "done"


# ---------------- 设备台账（名称、区域、备注）----------------
EQUIPMENT_FIELDS = ("name", "area", "note")
EQUIPMENT_MAX = {"name": 200, "area": 200, "note": 5000}


def equipment_name(text: str, lang: str) -> str:
    return fit(translator.to_latin(text) if lang == "sr" else text, EQUIPMENT_MAX["name"])


def equipment_missing(e, fields=EQUIPMENT_FIELDS) -> list[str]:
    """哪些字段只填了一部分语言（需要翻译补齐）。"""
    out = []
    for f in fields:
        vals = [getattr(e, f"{f}_{l}") for l in LANGS]
        if any(vals) and not all(vals):
            out.append(f)
    return out


def _translate_equipment_field(field: str, text: str) -> translator.Translation:
    # 设备、部件、备件只共用短标签。备注即使很短也可能含人名。
    if field in ("name", "area"):
        return translate_text(text, shared=True)
    return translate_text(text)


def translate_equipment(equipment_id: int, *, part: bool = False) -> str:
    """把设备名称 / 区域 / 备注空着的语言翻译补上（填了的不动，人工改过的也不会被覆盖）。"""
    model = EquipmentPart if part else Equipment
    fields = ("name",) if part else EQUIPMENT_FIELDS
    entity = "equipment_part" if part else "equipment"
    with SessionLocal() as db:
        e = db.get(model, equipment_id)
        if e is None:
            return "missing"
        todo = {}
        for f in equipment_missing(e, fields):
            vals = {l: getattr(e, f"{f}_{l}") for l in LANGS}
            preferred = getattr(e, "source_lang", None)
            src_lang = preferred if vals.get(preferred) else next(l for l in LANGS if vals[l])
            todo[f] = (src_lang, vals[src_lang])
        if not todo:
            if not part and e.translation_status != "done":
                e.translation_status = "done"
                db.commit()
            return "done"
    try:
        results = {f: _translate_equipment_field(f, text) for f, (_, text) in todo.items()}
    except translator.TranslationError as err:
        if translator.is_configured():
            log.warning("translate equipment %s failed: %s", equipment_id, err)
        return "pending"
    with SessionLocal() as db:
        begin_sqlite_write(db)
        e = db.get(model, equipment_id, with_for_update=True)
        if e is None:
            return "missing"
        new = {}
        for f, (src_lang, text) in todo.items():
            if getattr(e, f"{f}_{src_lang}") != text:
                return "stale"  # 翻译期间被改过，等下一轮
            for l in LANGS:
                if not getattr(e, f"{f}_{l}"):
                    v = fit(results[f].get(l) or text, EQUIPMENT_MAX[f])
                    setattr(e, f"{f}_{l}", v)
                    new[f"{f}_{l}"] = v
        if not part:
            e.translation_status = "done"
        audit.log(db, user_id=None, action="translate", entity=entity, entity_id=e.id, new=new)
        db.commit()
        return "done"


# ---------------- 任务的班次日志 ----------------
def translate_log(log_id: int) -> str:
    """把日志缺的语言翻译补上（原文原样保留，原文语言以模型判断为准）。"""
    from .models import TaskLog

    with SessionLocal() as db:
        x = db.get(TaskLog, log_id)
        if x is None or x.deleted_at is not None:
            return "missing"
        src = getattr(x, f"content_{x.source_lang}")
        if all(getattr(x, f"content_{l}") for l in LANGS) or not src:
            if x.translation_status != "done":
                x.translation_status = "done"
                db.commit()
            return "done"
        if not translator.is_configured():
            return x.translation_status
        glossary = load_glossary(db)
    try:
        with client_factory() as client:
            r = translator.translate(src, glossary, client=client)
    except translator.TranslationError as e:
        log.warning("translate log %s failed: %s", log_id, e)
        return "pending"
    with SessionLocal() as db:
        begin_sqlite_write(db)
        x = db.get(TaskLog, log_id, with_for_update=True)
        if x is None or x.deleted_at is not None or getattr(x, f"content_{x.source_lang}") != src:
            return "stale"
        new = _fill_translations(x, "content", "source_lang", src, r)
        for k, v in new.items():
            setattr(x, k, v)
        x.translation_status = "done"
        audit.log(db, user_id=None, action="translate", entity="task_log", entity_id=x.id, new=new)
        db.commit()
        return "done"


_doc_queued: set[int] = set()


def enqueue_doc(doc_id: int) -> None:
    if not translator.is_configured():
        return
    if not _threads:
        translate_doc(doc_id)
        return
    with _lock:
        if doc_id in _doc_queued:
            return
        _doc_queued.add(doc_id)
    _queue.put(("doc", doc_id))


def missing_doc_titles(doc: EquipmentDoc) -> list[str]:
    return [lang for lang in LANGS if not (getattr(doc, f"title_{lang}") or "").strip()]


def translate_doc(doc_id: int) -> None:
    try:
        with SessionLocal() as db:
            doc = db.get(EquipmentDoc, doc_id)
            if not doc or not doc.is_active or not (missing := missing_doc_titles(doc)):
                return
            title = doc.title
            cols = [getattr(EquipmentDoc, f"title_{lang}") for lang in missing]
            cached = db.execute(select(*cols).where(
                EquipmentDoc.title == title, EquipmentDoc.is_active.is_(True),
                EquipmentDoc.id != doc_id, *(func.trim(col) != "" for col in cols)).limit(1)).first()
        values = dict(zip(missing, cached)) if cached else {}
        if not values:
            tr = translate_text(title, shared=True)
            values = {lang: getattr(tr, lang) for lang in missing}
        with SessionLocal() as db:
            begin_sqlite_write(db)
            doc = db.get(EquipmentDoc, doc_id, with_for_update=True)
            if not doc or not doc.is_active or doc.title != title:
                return
            for lang in missing_doc_titles(doc):
                if value := values.get(lang):
                    setattr(doc, f"title_{lang}", fit(value, 500))
            db.commit()
    except translator.TranslationError:
        log.warning("equipment document %s translation pending", doc_id)
    finally:
        with _lock:
            _doc_queued.discard(doc_id)


def enqueue_log(log_id: int) -> None:
    if not _threads:
        translate_log(log_id)
        return
    _queue.put(("log", log_id))


def enqueue_equipment(equipment_id: int) -> None:
    if not _threads:
        translate_equipment(equipment_id)
        return
    _queue.put(("equipment", equipment_id))


def translate_part(part_id: int) -> str:
    return translate_equipment(part_id, part=True)


def enqueue_part(part_id: int) -> None:
    if not _threads:
        translate_part(part_id)
        return
    _queue.put(("part", part_id))


def enqueue_project(project_id: int) -> None:
    if not _threads:
        translate_project(project_id)
        return
    _queue.put(("project", project_id))


def enqueue(task_id: int) -> None:
    if not _threads:
        translate_task(task_id)
        return
    with _lock:
        if task_id in _queued:
            return
        _queued.add(task_id)
    _queue.put(task_id)



# ---------------- 备件名称 / 备注（只在后台补空缺，保存和Excel事务不访问AI） ----------------
def _spare_missing_clause():
    fields = []
    for field in ("name", "note"):
        columns = [getattr(SparePart, f"{field}_{lang}") for lang in LANGS]
        fields.append(and_(or_(*(and_(col.is_not(None), col != "") for col in columns)),
                           or_(*(or_(col.is_(None), col == "") for col in columns))))
    return or_(*fields)


def enqueue_spare(spare_id: int) -> None:
    """Always queue: never fall back to synchronous translation in an API thread."""
    if not translator.is_configured():
        return
    with _lock:
        if spare_id in _spare_queued or spare_id in _spare_running:
            return
        _spare_queued.add(spare_id)
    _queue.put(("spare", spare_id))


def translate_spare(spare_id: int) -> str:
    with _lock:
        if spare_id in _spare_running:
            return "running"
        _spare_running.add(spare_id)
        _spare_queued.discard(spare_id)
    try:
        return _translate_spare(spare_id)
    finally:
        with _lock:
            _spare_running.discard(spare_id)


def _translate_spare(spare_id: int) -> str:
    with SessionLocal() as db:
        part = db.get(SparePart, spare_id)
        if part is None:
            return "missing"
        preferred = part.source_lang
        todo = {}
        for field in equipment_missing(part, ("name", "note")):
            values = {lang: getattr(part, f"{field}_{lang}") for lang in LANGS}
            src_lang = preferred if values.get(preferred) else next(lang for lang in LANGS if values[lang])
            todo[field] = (src_lang, values[src_lang])
        if not todo:
            return "done"
    try:
        results = {field: _translate_equipment_field(field, text) for field, (_, text) in todo.items()}
    except translator.TranslationError as error:
        log.warning("translate spare %s failed: %s", spare_id, error)
        return "pending"
    with SessionLocal() as db:
        part = db.get(SparePart, spare_id, with_for_update=True)
        if part is None:
            return "missing"
        stale = False
        for field, (src_lang, text) in todo.items():
            if part.source_lang != preferred or getattr(part, f"{field}_{src_lang}") != text:
                stale = True
                continue
            filled = {}
            for lang in LANGS:
                target = getattr(SparePart, f"{field}_{lang}")
                translated = results[field].get(lang)
                if lang == src_lang or not translated:
                    continue
                # The conditional update also protects a manual edit that wins
                # a race on SQLite, where SELECT FOR UPDATE is not a lock.
                changed = db.execute(update(SparePart).where(
                    SparePart.id == spare_id, SparePart.source_lang == preferred,
                    getattr(SparePart, f"{field}_{src_lang}") == text,
                    or_(target.is_(None), target == ""),
                ).values({target.key: translated}).execution_options(synchronize_session=False))
                if changed.rowcount:
                    filled[target.key] = translated
            if filled:
                audit.log(db, user_id=None, action="translate", entity="spare_part", entity_id=spare_id,
                          field=field, new=filled)
        db.commit()
        db.refresh(part)
        return "stale" if stale else "done" if not equipment_missing(part, ("name", "note")) else "pending"


# ---------------- 监控视频拓扑图缺的译文 ----------------
_camera_queued: set[int] = set()


def enqueue_camera_text(text_id: int) -> None:
    """只排队，不在保存请求里当场翻译（页面每改一处就保存）。没开后台线程时留着「待翻译」。"""
    if not _threads or not translator.is_configured():
        return
    with _lock:
        if text_id in _camera_queued:
            return
        _camera_queued.add(text_id)
    _queue.put(("camera", text_id))


def translate_camera_text(text_id: int) -> str:
    """补上空着的语言（已有的不动）。"""
    try:
        with SessionLocal() as db:
            x = db.get(CameraText, text_id)
            if x is None or x.translation_status != "pending":
                return "missing" if x is None else x.translation_status
            source, shared = x.source, x.shared
        result = error = None
        try:
            result = translate_text(source, shared=True) if shared else translate_text(source)
        except translator.TranslationError as e:
            error = e
            log.warning("translate camera text %s failed: %s", text_id, e)
            if not translator.is_configured():
                return "pending"
        with SessionLocal() as db:
            begin_sqlite_write(db)
            x = db.get(CameraText, text_id, with_for_update=True)
            if x is None:
                return "missing"
            if error:
                x.translation_attempts += 1
                if x.translation_attempts >= get_settings().translate_max_attempts:
                    x.translation_status = "failed"
            else:
                for l in LANGS:
                    if not getattr(x, f"text_{l}"):
                        setattr(x, f"text_{l}", result.get(l) or source)
                x.translation_status = "done"
            x.updated_at = utcnow()
            db.commit()
            return x.translation_status
    finally:
        with _lock:
            _camera_queued.discard(text_id)


# ---------------- 共用短译文 ----------------
_translations_queued = False


def enqueue_translations(after: int = 0) -> None:
    global _translations_queued
    if not _threads:
        return
    with _lock:
        if _translations_queued:
            return
        _translations_queued = True
    _queue.put(("translations", after))


def fill_point_names(texts, before):
    # 译文已提交，测点回填失败不能中断后续批次。
    try:
        screen_texts.fill_points(texts, before)
    except Exception:
        log.exception("回填 WinCC 测点备注失败")


def translate_translations(after: int = 0) -> None:
    """每次只处理一批，下一批排到队尾。本轮没答好的留给定时重试。"""
    global _translations_queued
    pending = (Translation.status == "pending", ~Translation.manual)
    try:
        with SessionLocal() as db:
            batch, size = {}, 0
            query = select(Translation.id, Translation.text).where(*pending, Translation.id > after)
            for ident, text in db.execute(query.order_by(Translation.id).limit(40)):
                if batch and size + len(text) > 2500:
                    break
                batch[ident] = text
                size += len(text)
            if not batch:
                return
            glossary = load_glossary(db)
            known = translations.lookup(db, batch.values(), glossary=glossary)

        answers = {t: v for t, v in known.items() if all(v.values())}
        jobs = [t for t in batch.values() if t not in answers]
        unavailable = False
        before = {}
        if jobs and translator.is_configured():
            with SessionLocal() as db:
                before = screen_texts.point_snapshot(db, batch.values())
            try:
                with client_factory() as client:
                    result = translator.translate_phrases(jobs, glossary, known=known, client=client)
                answers.update(zip(jobs, result))
            except translator.BadAnswer:
                answers.update(dict.fromkeys(jobs))  # 整批没有可用答案，每条计一次失败
            except translator.TranslationError as e:
                unavailable = True
                log.warning("translate phrases failed: %s", e)  # 接口不通仍可写入命中的术语

        with SessionLocal.begin() as db:
            begin_sqlite_write(db)
            query = select(Translation).where(*pending, Translation.id.in_(batch)).with_for_update()
            for row in db.scalars(query.order_by(Translation.key)):
                if row.text not in answers:
                    continue
                new = answers[row.text] or {}
                answer = {k: getattr(row, k) or new.get(k) for k in LANGS}
                if translations.valid(row.text, answer):
                    row.zh, row.sr, row.en = answer["zh"], answer["sr"], answer["en"]
                    row.status = "done"
                    audit.log(db, user_id=None, action="translate", entity="translation", entity_id=row.id, new=answer)
                else:
                    row.attempts += 1
                    if row.attempts >= get_settings().translate_max_attempts:
                        row.status = "failed"
        fill_point_names(set(batch.values()), before)
    finally:
        with _lock:
            _translations_queued = False

    if unavailable:
        return
    last = max(batch)
    with SessionLocal() as db:
        if db.scalar(select(Translation.id).where(*pending, Translation.id > last).limit(1)):
            enqueue_translations(last)


# ---------------- 意见反馈（内容、回复）----------------
_feedback_queued: set[int] = set()


def enqueue_feedback(feedback_id: int) -> None:
    if not _threads:
        translate_feedback(feedback_id)
        return
    with _lock:
        if feedback_id in _feedback_queued:
            return
        _feedback_queued.add(feedback_id)
    _queue.put(("feedback", feedback_id))


def _feedback_source(x: Feedback, field: str) -> tuple[str | None, str | None]:
    lang = getattr(x, f"{field}_lang")
    return lang, getattr(x, f"{field}_{lang}") if lang else None


def _feedback_missing(x: Feedback) -> list[str]:
    return [f for f in ("content", "reply")
            if _feedback_source(x, f)[1] and not all(getattr(x, f"{f}_{l}") for l in LANGS)]


def translate_feedback(feedback_id: int) -> str:
    """补上内容和回复缺的译文（原文原样保留，原文语言以模型判断为准）。"""
    with _lock:
        _feedback_queued.discard(feedback_id)  # 先放开：翻译期间又写了回复，要能再排一次
    with SessionLocal() as db:
        x = db.get(Feedback, feedback_id)
        if x is None:
            return "missing"
        jobs = [(f, *_feedback_source(x, f)) for f in _feedback_missing(x)]
        if not jobs:
            if x.translation_status != "done":
                x.translation_status = "done"
                db.commit()
            return "done"
        if not translator.is_configured() or x.translation_status == "failed":
            return x.translation_status
    results, failed = [], False
    for field, lang, text in jobs:
        try:
            results.append((field, lang, text, translate_text(text)))
        except translator.TranslationError as e:
            failed = True
            log.warning("translate feedback %s %s failed: %s", feedback_id, field, e)
    with SessionLocal() as db:
        begin_sqlite_write(db)
        x = db.get(Feedback, feedback_id, with_for_update=True)
        if x is None:
            return "missing"
        for field, lang, text, r in results:
            if _feedback_source(x, field) != (lang, text):
                continue  # 翻译期间回复又改了：这次作废
            new = _fill_translations(x, field, f"{field}_lang", text, r)
            for k, v in new.items():
                setattr(x, k, v)
            audit.log(db, user_id=None, action="translate", entity="feedback", entity_id=x.id, field=field, new=new)
        if not _feedback_missing(x):
            x.translation_status = "done"
        elif failed:
            x.translation_attempts += 1
            if x.translation_attempts >= get_settings().translate_max_attempts:
                x.translation_status = "failed"
        db.commit()
        return x.translation_status


_experience_queued: set[int] = set()


def enqueue_experience(ident: int) -> None:
    if not translator.is_configured():
        return
    with _lock:
        if ident in _experience_queued:
            return
        _experience_queued.add(ident)
    if _threads:
        _queue.put(("experience", ident))
    else:
        translate_experience(ident)


def translate_experience(ident: int) -> None:
    """只补空着的两种译文。调用期间用户可能再次修改，写回前按栏目核对原文。"""
    try:
        with SessionLocal() as db:
            card = db.get(ExperienceCard, ident)
            if not card:
                return
            jobs = [(k, lang, card.fields[k][lang]) for k, lang in card.pending.items()]
        for key, lang, original in jobs:
            try:
                result = translate_text(original)
            except translator.TranslationError:
                continue
            with SessionLocal.begin() as db:
                begin_sqlite_write(db)
                card = db.get(ExperienceCard, ident, with_for_update=True)
                if not card or card.pending.get(key) != lang or card.fields[key][lang] != original:
                    continue
                values = dict(card.fields[key])
                for target in LANGS:
                    if not values[target]:
                        s = result.get(target)
                        values[target] = fit(translator.to_latin(s) if target == "sr" else s, 2000)
                if all(values.values()):
                    card.fields = card.fields | {key: values}
                    card.pending = {k: v for k, v in card.pending.items() if k != key}
                    if not card.pending:
                        card.translation_status = "done"
                    card.updated_at = utcnow()
    finally:
        with _lock:
            _experience_queued.discard(ident)


def _work() -> None:
    handlers = {
        "experience": translate_experience, "doc": translate_doc, "equipment": translate_equipment,
        "part": translate_part, "spare": translate_spare, "log": translate_log, "project": translate_project,
        "camera": translate_camera_text, "feedback": translate_feedback, "translations": translate_translations,
    }
    while True:
        tid = _queue.get()
        if tid is None:
            return
        if isinstance(tid, tuple):  # ("project", id) / ("equipment", id) / ("log", id)
            try:
                handlers[tid[0]](tid[1])
            except Exception:  # noqa: BLE001
                log.exception("translate %s %s crashed", *tid)
            continue
        with _lock:
            _queued.discard(tid)
        try:
            translate_task(tid)
        except Exception:  # noqa: BLE001  一条出错不能让线程退出
            log.exception("translate task %s crashed", tid)


def start_workers() -> None:
    if _threads:
        return
    for i in range(WORKERS):
        t = threading.Thread(target=_work, daemon=True, name=f"translate-{i}")
        t.start()
        _threads.append(t)


def stop_workers() -> None:
    for _ in _threads:
        _queue.put(None)
    _threads.clear()


_doc_cursor = 0


def retry_doc_titles() -> None:
    """按 ID 循环补译，避免前 25 条反复失败时挡住后面的资料。"""
    global _doc_cursor
    missing = or_(*(func.trim(func.coalesce(getattr(EquipmentDoc, f"title_{lang}"), "")) == ""
                    for lang in LANGS))
    with SessionLocal() as db:
        ids = db.scalars(select(EquipmentDoc.id).where(
            EquipmentDoc.is_active.is_(True), EquipmentDoc.id > _doc_cursor, missing
        ).order_by(EquipmentDoc.id).limit(25)).all()
    _doc_cursor = ids[-1] if len(ids) == 25 else 0
    for doc_id in ids:
        enqueue_doc(doc_id)


def retry_pending() -> int:
    """定时任务：把所有待翻译的任务放进队列。返回条数。"""
    if not translator.is_configured():
        return 0
    with SessionLocal() as db:
        cards = db.scalars(select(ExperienceCard.id).where(ExperienceCard.translation_status == "pending")
                           .order_by(ExperienceCard.updated_at).limit(50)).all()
        ids = db.scalars(select(Task.id).where(Task.translation_status == "pending")
                         .order_by(Task.updated_at).limit(200)).all()
    for ident in cards:
        enqueue_experience(ident)
    for tid in ids:
        enqueue(tid)
    with SessionLocal() as db:
        pids = db.scalars(select(Project.id).where(Project.translation_status == "pending").limit(50)).all()
    for pid in pids:
        enqueue_project(pid)
    with SessionLocal() as db:
        eids = db.scalars(select(Equipment.id).where(Equipment.translation_status == "pending").limit(50)).all()
    for eid in eids:
        enqueue_equipment(eid)
    with SessionLocal() as db:
        part_ids = db.scalars(select(EquipmentPart.id).where(
            EquipmentPart.is_active.is_(True),
            or_(EquipmentPart.name_zh.is_(None), EquipmentPart.name_sr.is_(None), EquipmentPart.name_en.is_(None)),
        ).order_by(EquipmentPart.id).limit(50)).all()
    for pid in part_ids:
        enqueue_part(pid)
    with SessionLocal() as db:
        spare_ids = db.scalars(select(SparePart.id).where(
            SparePart.is_active.is_(True), _spare_missing_clause()).order_by(SparePart.id).limit(50)).all()
    for sid in spare_ids:
        enqueue_spare(sid)
    retry_doc_titles()
    from . import drawing_translate

    drawing_translate.kick()  # 到时间的图纸（上传几分钟后自动翻译）、上次没翻完的
    drawing_translate.kick(texts=True)
    with SessionLocal() as db:
        if db.scalar(select(Translation.id).where(Translation.status == "pending").limit(1)):
            enqueue_translations()
        camera_ids = db.scalars(select(CameraText.id).where(CameraText.translation_status == "pending").order_by(CameraText.id).limit(50)).all()
    for cid in camera_ids:
        enqueue_camera_text(cid)
    with SessionLocal() as db:
        fids = db.scalars(select(Feedback.id).where(Feedback.translation_status == "pending").order_by(Feedback.id).limit(50)).all()
    for fid in fids:
        enqueue_feedback(fid)
    from .models import TaskLog

    with SessionLocal() as db:
        lids = db.scalars(select(TaskLog.id).where(TaskLog.translation_status == "pending",
                                                   TaskLog.deleted_at.is_(None)).limit(100)).all()
    for lid in lids:
        enqueue_log(lid)
    return len(ids)


def reset_failed(db: Session, task_ids: list[int] | None = None) -> int:
    """管理员手动重试：把 failed 改回 pending。"""
    q = select(Task).where(Task.translation_status == "failed")
    if task_ids:
        q = q.where(Task.id.in_(task_ids))
    n = 0
    for t in db.scalars(q):
        t.translation_status = "pending"
        t.translation_attempts = 0
        n += 1
    return n


# ---------------- 定时任务 ----------------
_scheduler = None


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        return
    from apscheduler.schedulers.background import BackgroundScheduler

    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(screen_texts.backfill, "date", id="register_wincc_screens", misfire_grace_time=None)
    _scheduler.add_job(retry_pending, "interval", seconds=get_settings().translate_retry_seconds,
                       id="translate_retry", max_instances=1, coalesce=True, next_run_time=utcnow())
    from . import experience, fault_snapshots

    _scheduler.add_job(experience.schedule, "interval", seconds=60, id="experience",
                       max_instances=1, coalesce=True, next_run_time=utcnow())

    _scheduler.add_job(fault_snapshots.run_due, "interval", seconds=60, id="fault_snapshots",
                       max_instances=1, coalesce=True, next_run_time=utcnow())
    # 定期巡查：每分钟检查一次有没有到时间的巡查项
    from . import inspection_service

    _scheduler.add_job(inspection_service.run_due, "interval", seconds=60, id="inspections",
                       max_instances=1, coalesce=True, next_run_time=utcnow())
    # 项目：可移交的子项目下班后没做完，自动移交给下一个班组
    from . import project_service

    _scheduler.add_job(project_service.auto_handover_job, "interval", seconds=60, id="project_handover",
                       max_instances=1, coalesce=True, next_run_time=utcnow())
    from . import exam_comments, exam_excel, exam_papers, knowledge, storage_service

    from .routers import document_reviews
    _scheduler.add_job(exam_papers.run_due, "interval", seconds=60, id="exam_deadlines",
                       max_instances=1, coalesce=True, next_run_time=utcnow())
    _scheduler.add_job(exam_comments.run_due, "interval", seconds=60, id="exam_comments",
                       max_instances=1, coalesce=True, next_run_time=utcnow())
    _scheduler.add_job(exam_excel.cleanup, "interval", minutes=30, id="expire_exam_imports",
                       max_instances=1, coalesce=True, next_run_time=utcnow())
    _scheduler.add_job(document_reviews.cleanup, "interval", minutes=30, id="expire_reviews",
                       max_instances=1, coalesce=True, next_run_time=utcnow())
    _scheduler.add_job(knowledge.index_pending, "interval", seconds=60, id="document_index",
                       max_instances=1, coalesce=True, next_run_time=utcnow())

    # 原图归档：每天 02:50（工厂时区），在 03:40 的备份之前
    _scheduler.add_job(storage_service.archive_job, "cron", hour=2, minute=50, id="archive_originals",
                       timezone=get_settings().tz, max_instances=1, coalesce=True)
    # 员工提前登记的换班组（例如「下周一起调到 2 班」）：到那天自动生效
    _scheduler.add_job(_sync_workers, "interval", seconds=60, id="worker_sync",
                       max_instances=1, coalesce=True, next_run_time=utcnow())
    from .task_plan_service import activation_job

    _scheduler.add_job(activation_job, "interval", seconds=60, id="task_plan_activation",
                       max_instances=1, coalesce=True, next_run_time=utcnow())
    # AI 定期报表（日报 / 周报 / 月报）：每 5 分钟看一次到没到点；都关着时只读一下设置
    from . import report_schedule

    _scheduler.add_job(report_schedule.run_due, "interval", seconds=300, id="ai_report_schedule",
                       max_instances=1, coalesce=True)
    from .wincc import push as wincc_push

    wincc_push.start(_scheduler)
    _scheduler.start()


def _sync_workers() -> None:
    from . import worker_history
    from .schedule_service import local_now

    try:
        with SessionLocal() as db:
            worker_history.sync_current(db, local_now().date())
    except Exception:  # noqa: BLE001 —— 定时任务出错不能把调度器弄停
        log.exception("worker sync failed")


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        from .wincc import push as wincc_push

        wincc_push.stop()
        _scheduler.shutdown(wait=False)
        _scheduler = None
