"""故障快照。数据库保存计划和索引，曲线按点压缩，时间范围统一左闭右开。"""

import logging
import os
import struct
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from zipfile import ZIP_DEFLATED, ZipFile

from sqlalchemy import func, select, tuple_, update
from sqlalchemy.orm import load_only, raiseload

from . import equipment_parts, storage_service, task_equipment
from .db import SessionLocal
from .models import (
    EquipmentPart,
    EquipmentPoint,
    FaultSnapshot,
    Task,
    WinccEvent,
    WinccPoint,
    WinccSource,
    utcnow,
)
from .task_service import aware
from .wincc import store

log = logging.getLogger(__name__)
HOUR = 3600000
DAY = HOUR * 24
WINDOWS = {"sec": (2 * HOUR, HOUR), "minute": (7 * DAY, DAY)}
GRACE = timedelta(minutes=20)
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def ms(dt):
    return (aware(dt) - EPOCH) // timedelta(milliseconds=1) if dt is not None else None


def instant(t):
    return EPOCH + timedelta(milliseconds=t)


def started(root):
    return min(ms(root.recorded_at), ms(root.start_at or root.recorded_at))


def bounds(at, precision, now):
    before, after = WINDOWS[precision]
    return at - before, min(now, at + after)


def endpoints(db, ids, *, backwards=False):
    """由任一段批量找首段或末段，只沿 source_task_id 走，接续也算。"""
    if not ids:
        return {}
    chain = (
        select(Task.id.label("seed"), Task.id, Task.source_task_id)
        .where(Task.id.in_(ids))
        .cte(recursive=True)
    )
    join = Task.id == chain.c.source_task_id if backwards else Task.source_task_id == chain.c.id
    chain = chain.union_all(select(chain.c.seed, Task.id, Task.source_task_id).join(chain, join))
    end = (
        chain.c.source_task_id.is_(None)
        if backwards
        else ~select(Task.id).where(Task.source_task_id == chain.c.id).exists()
    )
    return dict(db.execute(select(chain.c.seed, chain.c.id).where(end)).all())


def _points(db, eid):
    q = (
        select(EquipmentPoint, WinccPoint, WinccSource.name, EquipmentPart)
        .join(WinccPoint, WinccPoint.id == EquipmentPoint.point_id)
        .outerjoin(WinccSource, WinccSource.code == WinccPoint.source)
        .outerjoin(EquipmentPart, EquipmentPart.id == EquipmentPoint.part_id)
        .where(EquipmentPoint.equipment_id == eid)
        .order_by(WinccPoint.id)
    )
    return [
        {
            "id": p.id,
            "source": p.source,
            "source_name": name or p.source,
            "item_id": p.item_id,
            "name": equipment_parts.names(p),
            "unit": p.unit,
            "kind": p.kind,
            "decimals": p.decimals,
            "role": link.role,
            "lo": p.lo,
            "hi": p.hi,
            "part": equipment_parts.names(part) if part else None,
        }
        for link, p, name, part in db.execute(q)
    ]


def include_linked(db, row):
    """只追加新点。已留存的点即使改名、改用途或解除关联也保持原样。"""
    known = {p["id"] for p in row.points}
    extra = [p for p in _points(db, row.equipment_id) if p["id"] not in known]
    if extra:
        row.points = row.points + extra


def _ceil_second(t):
    return (t + 999) // 1000


def infer(history, points, offsets, cycles, at):
    """只认连续两个应采样时刻的跳变，不跨缺测、坏质量猜测。"""
    start = at - 12 * HOUR
    for role, value, source in (("fault", 1, "signal"), ("run", 0, "stop")):
        latest = None
        for p in points:
            if p["role"] != role:
                continue
            src = p["source"]
            delta = offsets[src] or 0
            a, b = _ceil_second(start + delta) - 10, (at + delta) // 1000 + 1
            periods = store.periods(cycles[src], a, b)
            _, until, step = next(periods)
            prev = None
            for t, v in history.snapshot_seconds(p["id"], a, b):
                while t >= until:
                    _, until, step = next(periods)
                stamp = t * 1000 - delta
                if prev == (t, 1 - value) and v == value and stamp >= start:
                    latest = max(latest or stamp, stamp)
                prev = (t + step, v)
        if latest is not None:
            return latest, source
    latest = None
    with SessionLocal() as db:
        for src, offset in offsets.items():
            delta = offset or 0
            ids = [p["id"] for p in points if p["source"] == src]
            alarm = db.scalar(
                select(func.max(WinccEvent.at)).where(
                    WinccEvent.kind.in_(("hi", "lo")),
                    WinccEvent.point_id.in_(ids),
                    WinccEvent.at.between(start + delta, at + delta),
                )
            )
            if alarm is not None:
                latest = max(latest or start, alarm - delta)
    return (latest, "alarm") if latest is not None else (at, "task")


# 文件版本 1。每点每精度一个压缩块，按服务器毫秒定位；分钟另存好样本数，抽稀按它加权。
FORMATS = {"sec": struct.Struct("<qd"), "minute": struct.Struct("<qdddB")}
VERSION = b"wincc-snapshot/1"


def file_path(rel):
    root = storage_service.upload_root() / "wincc_snapshots"
    path = (storage_service.upload_root() / rel).resolve()
    if root not in path.parents or path.suffix != ".bin":
        raise FileNotFoundError
    return path


def _cells(archive, pid, precision):
    if archive is None:
        return
    if archive.comment != VERSION:
        raise ValueError("不支持的快照版本")
    # 补关联前的文件没有该点。若只缺一种精度，仍按文件损坏处理。
    if all(f"{pid}/{key}" not in archive.NameToInfo for key in WINDOWS):
        return
    block = archive.getinfo(f"{pid}/{precision}")
    if block.file_size > 12000 * FORMATS[precision].size:
        raise ValueError("快照数据块过大")
    for row in FORMATS[precision].iter_unpack(archive.read(block)):
        if precision == "sec":
            t, v = row
            yield t, v, v, v, 1
        else:
            yield row


def _merge(history, old, earlier, pid, precision, start, end, delta):
    cells = {
        t: (avg, low, high, n) for t, avg, low, high, n in _cells(old, pid, precision) if start <= t < end
    }
    # 人改了时刻又改回去，历史库可能已清理。只在移动窗口时回看重叠的旧文件。
    # 逐个打开，避免多次改时刻后同时持有大量文件句柄。
    for stamp, rel in earlier.items():
        before, after = WINDOWS[precision]
        if int(stamp) + after <= start or int(stamp) - before >= end:
            continue
        with _previous(rel) as archive:
            for t, avg, low, high, n in _cells(archive, pid, precision):
                if start <= t < end and (t not in cells or n > cells[t][3]):
                    cells[t] = (avg, low, high, n)
    a, b = _ceil_second(start + delta), _ceil_second(end + delta)
    if precision == "sec":
        for t, v in history.snapshot_seconds(pid, a, b):
            cells.setdefault(t * 1000 - delta, (v, v, v, 1))
    else:
        for row in history.rows("minute", [pid], a, b):
            t = row._mapping["t"] * 1000 - delta
            if row.n and (t not in cells or row.n > cells[t][3]):
                cells[t] = (row.avg, row.min, row.max, row.n)
    pack = FORMATS[precision].pack
    data = bytearray()
    good = 0
    for t in sorted(cells):
        avg, low, high, n = cells[t]
        good += n
        data.extend(pack(t, avg) if precision == "sec" else pack(t, avg, low, high, n))
    return data, good


def _previous(rel):
    # 备份缺文件时允许从历史重建。文件损坏或无权读取时保留原指针，走失败重试。
    if rel:
        path = file_path(rel)
        try:
            return ZipFile(path)
        except FileNotFoundError:
            pass
    return nullcontext()


def _write(row, at, now, history, offsets, cycles):
    rel = f"wincc_snapshots/{instant(at).year}/{row.id}-{uuid.uuid4().hex}.bin"
    path = file_path(rel)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    # 相同时刻只需保留最近成功的文件索引；实际文件永不覆盖或删除。
    previous_at = row.coverage.get("at")
    files = row.coverage.get("files", {})
    earlier = files if previous_at != at else {}
    coverage = {"counts": {}, "cycles": cycles, "at": at, "files": dict(files)}
    if row.path and previous_at is not None and previous_at != at:
        coverage["files"][str(previous_at)] = row.path
    coverage["files"].pop(str(at), None)
    try:
        with tmp.open("xb") as f:
            with (
                _previous(row.path) as old,
                ZipFile(f, "w", ZIP_DEFLATED, compresslevel=2) as out,
            ):
                out.comment = VERSION
                for p in row.points:
                    pid = p["id"]
                    counts = coverage["counts"][str(pid)] = {}
                    for precision in WINDOWS:
                        data, counts[precision] = _merge(
                            history,
                            old,
                            earlier,
                            pid,
                            precision,
                            *bounds(at, precision, now),
                            offsets[p["source"]] or 0,
                        )
                        out.writestr(f"{pid}/{precision}", data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return {"path": rel, "size": path.stat().st_size, "coverage": coverage}


def ratios(row, now):
    """分母随现在推进，按来源计算一次。使用留存的采集周期，不依赖来源仍存在。"""
    totals = {}
    for src, cycles in row.coverage.get("cycles", {}).items():
        delta = row.clock_offsets[src] or 0
        for precision in WINDOWS:
            a, b = bounds(ms(row.fault_at), precision, now)
            totals[src, precision] = store.expected(cycles, _ceil_second(a + delta), _ceil_second(b + delta))
    for p in row.points:
        counts = row.coverage.get("counts", {}).get(str(p["id"]), {})
        item = {k: v for k, v in p.items() if k != "source"}
        for precision in WINDOWS:
            n = totals.get((p["source"], precision), 0)
            item[precision + "_ratio"] = min(1, counts.get(precision, 0) / n) if n else 0
        yield item


def gaps(row, precision, start, end, step):
    result = {}
    if precision == "sec":
        for src, cycles in row.coverage.get("cycles", {}).items():
            delta = row.clock_offsets[src] or 0
            periods = store.periods(cycles, (start + delta) // 1000, _ceil_second(end + delta))
            result[src] = max(step, 1000 * max(period for _, _, period in periods))
    return [(p["id"], result.get(p["source"], step)) for p in row.points]


def series(archive, pid, precision, start, end, step):
    times = list(range(start, end, step))
    avg, low, high = ([None] * len(times) for _ in range(3))
    counts = [0] * len(times)
    for t, v, lo, hi, n in _cells(archive, pid, precision):
        if start <= t < end:
            i = (t - start) // step
            m = counts[i]
            avg[i] = avg[i] * (m / (m + n)) + v * (n / (m + n)) if m else v
            low[i] = min(low[i], lo) if m else lo
            high[i] = max(high[i], hi) if m else hi
            counts[i] += n
    return {"id": pid, "t": times, "avg": avg, "min": low, "max": high}


def _capture(row, now):
    history = store.history()
    offsets = dict(row.clock_offsets)
    at = ms(row.fault_at)
    cycles = {}
    # 固定同一份快照的时差，避免重发时几毫秒抖动把同一个采样点变成两个。
    clocks = list(history.snapshot_clocks({p["source"] for p in row.points}))
    for src, offset, period in clocks:
        delta = offsets.setdefault(src, offset) or 0
        cycles[src] = history.snapshot_periods(
            src, (at + delta - 8 * DAY) // 1000, _ceil_second(at + delta + DAY), period
        )
    source = row.fault_source
    if not row.path and source != "manual":
        at, source = infer(history, row.points, offsets, cycles, at)
    result = _write(row, at, ms(now), history, offsets, cycles)
    due = instant(at + DAY) + GRACE
    good = any(any(c.values()) for c in result["coverage"]["counts"].values())
    status = ("partial" if now < due else "done") if good else "empty"
    return result | {
        "clock_offsets": offsets,
        "fault_at": instant(at),
        "fault_source": source,
        "status": status,
        "next_at": due if now < due else None,
        "attempts": 0,
    }


# 部署为单进程。手动和定时共用一个工作线程，内存上限按一份算。
_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="fault_snapshot")
_lock = threading.Lock()
_pending = {}


def busy(ident):
    with _lock:
        return ident in _pending


def _work(ident, rev, now):
    try:
        with SessionLocal() as db:
            row = db.get(FaultSnapshot, ident)
            if not row or row.rev != rev:
                return
            # 定时补全也补点。只在截取成功且版本仍匹配时连同文件一起发布。
            include_linked(db, row)
        # 此时业务库连接已经归还。写文件、读历史均不持有业务库的写锁。
        try:
            values = _capture(row, now) | {"points": row.points}
        except Exception:
            log.exception("故障快照 %s 截取失败", ident)
            delay = min(60, 2 ** min(row.attempts, 6))
            values = {
                "status": "failed",
                "attempts": row.attempts + 1,
                "next_at": instant(ms(now)) + timedelta(minutes=delay),
            }
        # 人工修改和这条 UPDATE 在数据库串行。过期结果连失败状态也不能覆盖。
        with SessionLocal.begin() as db:
            db.execute(
                update(FaultSnapshot)
                .where(
                    FaultSnapshot.id == ident,
                    FaultSnapshot.rev == rev,
                    FaultSnapshot.fault_at == row.fault_at,
                )
                .values(**values, updated_at=utcnow())
            )
    finally:
        with _lock:
            if _pending.get(ident) == rev:
                del _pending[ident]


def enqueue(ident, rev, now=None):
    with _lock:
        if _pending.get(ident, 0) >= rev:
            return None
        _pending[ident] = rev
        return _pool.submit(_work, ident, rev, now or utcnow())


# 每轮检查最新一页，另用游标轮转旧记录。重启后从最近一页重新开始。
_task_cursor = None
_snapshot_cursor = 0
PAGE = 256


def _discover(db, now):
    global _task_cursor
    days = store.settings(db)["minute_days"]
    q = select(Task).options(load_only(Task.id, Task.kind, Task.status, Task.recorded_at), raiseload("*"))
    if 0 < days < (now - EPOCH).days:
        q = q.where(
            Task.recorded_at
            >= now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days + 1)
        )
    q = q.order_by(Task.recorded_at.desc(), Task.id.desc())
    tasks = list(db.scalars(q.limit(PAGE)))
    if _task_cursor and len(tasks) == PAGE:
        tasks.extend(db.scalars(q.where(tuple_(Task.recorded_at, Task.id) < _task_cursor).limit(PAGE)))
    cursor = (tasks[-1].recorded_at, tasks[-1].id) if len(tasks) >= PAGE else None
    links = task_equipment.linked_faults(db, tasks)
    roots = endpoints(db, {r.task_id for r in links}, backwards=True)
    # 即使移交的旧段仍写着故障，也只能看末段。按实际末段关联发现后加的设备。
    last = endpoints(db, set(roots.values()))
    existing = (
        set(
            db.execute(
                select(FaultSnapshot.root_task_id, FaultSnapshot.equipment_id).where(
                    FaultSnapshot.root_task_id.in_(last)
                )
            ).all()
        )
        if last
        else set()
    )
    created = 0
    for link in links:
        root = roots[link.task_id]
        eid = link.equipment_id
        if last[root] != link.task_id or (root, eid) in existing:
            continue
        if created == 3:
            return
        points = _points(db, eid)
        if points:
            db.add(
                FaultSnapshot(
                    root_task_id=root,
                    equipment_id=eid,
                    points=points,
                    fault_at=instant(started(db.get(Task, root))),
                    fault_source="task",
                    next_at=now,
                )
            )
            created += 1
    _task_cursor = cursor if len(tasks) == (2 * PAGE if _task_cursor else PAGE) else None


def _refresh(db, now):
    global _snapshot_cursor
    q = select(FaultSnapshot).options(
        load_only(
            FaultSnapshot.id,
            FaultSnapshot.root_task_id,
            FaultSnapshot.equipment_id,
            FaultSnapshot.ignored,
            FaultSnapshot.next_at,
            FaultSnapshot.rev,
        )
    )
    page = list(
        db.scalars(q.where(FaultSnapshot.id > _snapshot_cursor).order_by(FaultSnapshot.id).limit(PAGE))
    )
    _snapshot_cursor = page[-1].id if len(page) == PAGE else 0
    due = db.scalars(
        q.where(~FaultSnapshot.ignored, FaultSnapshot.next_at <= now)
        .order_by(FaultSnapshot.next_at, FaultSnapshot.id)
        .limit(6)
    )
    rows = list(dict.fromkeys([*due, *page]))
    if not rows:
        return []
    last = endpoints(db, {r.root_task_id for r in rows})
    tasks = list(
        db.scalars(
            select(Task)
            .where(Task.id.in_(last.values()))
            .options(load_only(Task.id, Task.status, Task.kind), raiseload("*"))
        )
    )
    devices = task_equipment.rows(db, tasks)
    faults = {
        (t.id, d.equipment_id)
        for t in tasks
        if t.status not in ("discarded", "handed_over")
        for d in devices[t.id]
        if task_equipment.is_fault(t.kind, d)
    }
    ready = []
    for r in rows:
        ignored = (last[r.root_task_id], r.equipment_id) not in faults
        if ignored != r.ignored:
            r.ignored = ignored
            r.updated_at = now
        if not ignored and r.next_at and aware(r.next_at) <= now and not busy(r.id):
            ready.append((r.id, r.rev))
    return ready[:3]


def run_due(now=None):
    now = aware(now or utcnow())
    with SessionLocal.begin() as db:
        if db.scalar(select(EquipmentPoint.point_id).limit(1)) is not None:
            _discover(db, now)
            db.flush()
        elif db.scalar(select(FaultSnapshot.id).limit(1)) is None:
            return
        ready = _refresh(db, now)
    futures = [enqueue(ident, rev, now) for ident, rev in ready]
    for future in futures:
        if future:
            future.result()
