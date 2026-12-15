"""把翻译结果写回任务：录入后在后台翻译，不阻塞录入；失败的由定时任务重试。

每条任务有三段需要翻译的文字：content（内容）、leftover（遗留问题）、discard_reason（废弃原因）。
各自记录原文语言；人工校对过的译文（manual_fields）不会被机器翻译覆盖。
"""

import logging
import queue
import threading
from collections.abc import Callable

import httpx
from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from . import audit, equipment_parts, translator
from .config import get_settings
from .db import SessionLocal
from .models import Equipment, EquipmentPart, GlossaryTerm, Project, SparePart, Task, utcnow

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


def needs_classify(task: Task) -> bool:
    """关联了设备、还没判断过部件 / 故障分类（人没改过）：不用翻译时也单独让模型判断一次。"""
    return bool(task.equipment_id) and task.classify_source is None and task.status != "discarded"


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
    new = {FIELDS[field]: result.source_lang}
    for l in LANGS:
        col = f"{field}_{l}"
        if l == result.source_lang:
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
        classify_only = not fields and needs_classify(task)
        if not fields and not classify_only:
            refresh_status(task)
            db.commit()
            return task.translation_status
        if not translator.is_configured():
            return task.translation_status  # 没配 Key：保持「待翻译」
        glossary = load_glossary(db)
        jobs = [(f, *source_text(task, f)) for f in (fields or ["content"])]
        equipment_id, kind = task.equipment_id, task.kind
        classify_field = "content" if "content" in fields or classify_only else "leftover"
        classify = None
        if equipment_id and task.classify_source != "manual" and (classify_only or classify_field in fields) and (
                classify_field == "content" or task.classify_source is None):
            parts = db.scalars(equipment_parts.parts_query().where(
                EquipmentPart.equipment_id == equipment_id, EquipmentPart.is_active.is_(True)))
            classify = {"parts": [{"id": p.id, "names": equipment_parts.names(p)} for p in parts]}
            if kind == "fault":
                classify["fault_categories"] = list(equipment_parts.CATEGORIES)
            elif not classify["parts"]:
                classify = None
        if classify_only and classify is None:  # 这台设备没有部件、也不是故障维修：没什么可判断的，不调接口
            task.classify_source = "ai"
            db.commit()
            return task.translation_status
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
        task = db.get(Task, task_id, with_for_update=True)
        if task is None:
            return "missing"
        for field, (text, result) in results.items():
            # 翻译期间原文被改过 → 这次结果作废，等下一轮
            if source_text(task, field)[1] != text:
                continue
            if field in fields:
                _apply(db, task, field, text, result)
            if (classify and field == classify_field and task.classify_source != "manual"
                    and (task.equipment_id, task.kind) == (equipment_id, kind)):
                part = db.get(EquipmentPart, result.part_id, with_for_update=True) if result.part_id else None
                audit.log_changes(db, task, {
                    "equipment_part_id": part.id if part and part.is_active and part.equipment_id == equipment_id else None,
                    "fault_category": result.fault_category if kind == "fault" else None,
                    "classify_source": "ai",
                }, user_id=None, entity="task", entity_id=task.id, action="translate")
        if error:
            task.translation_attempts = (task.translation_attempts or 0) + 1
            task.translation_error = error[:1000]
            task.translation_status = "failed" if task.translation_attempts >= s.translate_max_attempts else "pending"
        refresh_status(task)
        db.commit()
        return task.translation_status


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
def translate_text(text: str) -> translator.Translation:
    """当场翻译一小段文字（名称之类）。没配翻译或失败抛 TranslationError。"""
    if not translator.is_configured():
        raise translator.TranslationError("translation not configured")
    with SessionLocal() as db:
        glossary = load_glossary(db)
    with client_factory() as client:
        return translator.translate(text, glossary, client=client)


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
        tr = translate_text(src)
    except translator.TranslationError as e:
        log.info("name translation skipped: %s", e)
        tr = None
    for l in LANGS:
        if not names[l]:
            names[l] = (tr.get(l) if tr else "") or src
    return names


# ---------------- 项目名称 ----------------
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
        if not translator.is_configured():
            return p.translation_status
        glossary = load_glossary(db)
        db.rollback()
    try:
        with client_factory() as client:
            r = translator.translate(src, glossary, client=client)
    except translator.TranslationError as e:
        log.warning("translate project %s failed: %s", project_id, e)
        return "pending"
    with SessionLocal() as db:
        p = db.get(Project, project_id)
        if p is None or getattr(p, f"name_{p.source_lang}") != src:
            return "stale"  # 翻译期间名称被改过
        new = {"source_lang": r.source_lang}
        for l in LANGS:
            new[f"name_{l}"] = src if l == r.source_lang else r.get(l)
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
        if not translator.is_configured():
            return "pending" if part else e.translation_status
        glossary = load_glossary(db)
    results = {}
    try:
        with client_factory() as client:
            for f, (_l, text) in todo.items():
                results[f] = translator.translate(text, glossary, client=client)
    except translator.TranslationError as err:
        log.warning("translate equipment %s failed: %s", equipment_id, err)
        return "pending"
    with SessionLocal() as db:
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
        x = db.get(TaskLog, log_id)
        if x is None or getattr(x, f"content_{x.source_lang}") != src:
            return "stale"
        new = {"source_lang": r.source_lang}
        for l in LANGS:
            new[f"content_{l}"] = src if l == r.source_lang else r.get(l)
        for k, v in new.items():
            setattr(x, k, v)
        x.translation_status = "done"
        audit.log(db, user_id=None, action="translate", entity="task_log", entity_id=x.id, new=new)
        db.commit()
        return "done"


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
    if not translator.is_configured():
        return "pending"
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
        glossary = load_glossary(db)
        # No database transaction remains open while calling an external API.
    results = {}
    try:
        with client_factory() as client:
            for field, (_, text) in todo.items():
                results[field] = translator.translate(text, glossary, client=client)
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


def _work() -> None:
    while True:
        tid = _queue.get()
        if tid is None:
            return
        if isinstance(tid, tuple):  # ("project", id) / ("equipment", id) / ("log", id)
            try:
                {"equipment": translate_equipment, "part": translate_part, "spare": translate_spare, "log": translate_log, "project": translate_project}[tid[0]](tid[1])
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


def retry_pending() -> int:
    """定时任务：把所有待翻译的任务放进队列。返回条数。"""
    if not translator.is_configured():
        return 0
    with SessionLocal() as db:
        ids = db.scalars(select(Task.id).where(Task.translation_status == "pending")
                         .order_by(Task.updated_at).limit(200)).all()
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
    _scheduler.add_job(retry_pending, "interval", seconds=get_settings().translate_retry_seconds,
                       id="translate_retry", max_instances=1, coalesce=True, next_run_time=utcnow())
    # 定期巡查：每分钟检查一次有没有到时间的巡查项
    from . import inspection_service

    _scheduler.add_job(inspection_service.run_due, "interval", seconds=60, id="inspections",
                       max_instances=1, coalesce=True, next_run_time=utcnow())
    # 项目：可移交的子项目下班后没做完，自动移交给下一个班组
    from . import project_service

    _scheduler.add_job(project_service.auto_handover_job, "interval", seconds=60, id="project_handover",
                       max_instances=1, coalesce=True, next_run_time=utcnow())
    from . import storage_service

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
        _scheduler.shutdown(wait=False)
        _scheduler = None
