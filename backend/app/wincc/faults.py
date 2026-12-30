"""WinCC 自带的故障消息。收包只改内存，历史、当前状态、完整快照一起提交。"""

import struct
from dataclasses import dataclass, field

from sqlalchemy import delete, select, text, tuple_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from ..db import SessionLocal
from ..models import AppSetting, WinccAlarm, WinccAlarmLog, WinccSource
from . import protocol
from .store import DAY

MAX_PENDING = 20000
MAX_SNAPSHOTS = 32
MAX_PARTS = 512
SNAPSHOT_MS = 30000
MAX_HISTORY = 1000000
DELETE_BATCH = 5000
MAX_BATCHES = 10
CHECKPOINT = "wincc_alarm_snapshot_"


@dataclass
class Snapshot:
    at: int
    total: int
    active: int
    parts: dict = field(default_factory=dict)


def _order(session, seq):
    return struct.pack(">QQ", session, seq)


def _insert(db, table, rows):
    # RETURNING 让 SQLAlchemy 用多行 VALUES，避免 PostgreSQL 逐条往返。
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    stmt = insert(table)
    if table is WinccAlarmLog.__table__:
        stmt = stmt.on_conflict_do_nothing(index_elements=["source", "eid"])
    else:
        cols, new = table.c, stmt.excluded
        stmt = stmt.on_conflict_do_update(
            index_elements=["source", "key"],
            set_={c.name: new[c.name] for c in table.c if not c.primary_key},
            where=(cols.version != new.version) | (cols.packet_order < new.packet_order),
        )
    if rows:
        db.connection().execute(stmt.returning(table.c.source), list(rows)).close()


class FaultBuffer:
    def __init__(self):
        self.history = {}
        self.current = {}
        self.parts = {}
        self.ready = []
        self.overflow = 0
        # 快照后才第一次收到某个 key 的旧事件，重启后也不能让它复活。
        self.latest = {}
        with SessionLocal() as db:
            keys = [CHECKPOINT + chr(i) for i in range(65, 91)]
            for key, value in db.execute(select(AppSetting.key, AppSetting.value).where(AppSetting.key.in_(keys))):
                self.latest[key[-1]] = value["version"], bytes.fromhex(value["order"]), set(value["keys"])

    def remove(self, removed):
        # 已收事件仍要进历史。
        self.parts = {k: v for k, v in self.parts.items() if k[0] not in removed}
        self.current = {k: v for k, v in self.current.items() if k[0] not in removed}
        self.ready = [r for r in self.ready if r[0] not in removed]
        for src in removed:
            self.latest.pop(src, None)

    def receive(self, p, live, now):
        src, version = p.source, live["version"]
        order = _order(p.session, p.seq)
        last = self.latest.get(src)
        if last and last[0] != version:
            last = None
        if p.type == protocol.ALARM:
            a = p.alarm
            event = src, a["eid"]
            key = src, a["key"]
            current = not (p.flags & 2) and a["kind"] != "event"
            if (event not in self.history and len(self.history) >= MAX_PENDING) or (
                current and key not in self.current and len(self.current) >= MAX_PENDING
            ):
                self.overflow += 1
                return False
            common = {k: a[k] for k in ("at", "sev", "acked", "text", *protocol.ALARM_NAMES)}
            self.history.setdefault(event, dict(source=src, eid=a["eid"], kind=a["kind"], **common))
            if p.flags & 2:
                return True
            live["fault_session"] = max(live.get("fault_session", 0), p.session)
            if current and order > self.current.get(key, {}).get("packet_order", b""):
                closed = None if a["active"] else a["kind"]
                if last and order < last[1] and a["key"] not in last[2]:
                    order, closed = last[1], "sync"
                self.current[key] = dict(
                    source=src, key=a["key"], version=version, packet_order=order,
                    since=a["since"], started=a["since"] or a["at"],
                    closed=closed, closed_at=now if closed else None, **common,
                )
            return True

        if p.session < live.get("fault_session", 0) or (last and order <= last[1]):
            return False
        status = p.alarm_status
        if status["snap"] and not self._snapshot(p, now, version, last):
            return False
        live["fault_session"] = p.session
        if [p.session, p.seq] > live.get("fault_order", []):
            live["fault_order"] = [p.session, p.seq]
            live["fault_status"] = dict(state=status["state"], error=status["error"], status_at=now)
        return True

    def _snapshot(self, p, now, version, last):
        # 状态只认新序号，分片可乱序到达。
        src, status = p.source, p.alarm_status
        self.expire(now)
        ident = src, p.session, status["snap"]
        if status["total"] > MAX_PARTS or (ident not in self.parts and len(self.parts) >= MAX_SNAPSHOTS):
            return False
        snap = self.parts.setdefault(ident, Snapshot(now, status["total"], status["active"]))
        part = status["part"]
        if snap.total != status["total"] or snap.active != status["active"]:
            return False
        if part in snap.parts:
            return snap.parts[part] == (p.seq, status["keys"])
        snap.parts[part] = p.seq, status["keys"]
        if len(snap.parts) < snap.total:
            return True
        del self.parts[ident]
        first = _order(p.session, snap.parts[1][0])
        keys = {k for _, chunk in snap.parts.values() for k in chunk}
        if (
            len(keys) != snap.active or len(keys) != sum(len(chunk) for _, chunk in snap.parts.values())
            or len(self.ready) >= MAX_SNAPSHOTS or (last and first <= last[1])
        ):
            return False
        self.latest[src] = version, first, keys
        self.ready.append((src, version, first, keys, now))
        return True

    def expire(self, now):
        self.parts = {k: v for k, v in self.parts.items() if now - v.at < SNAPSHOT_MS}

    def flush(self):
        if not self.history and not self.ready:
            return
        with SessionLocal() as db:
            if db.get_bind().dialect.name == "postgresql":
                # 报警表被锁时留到下次，不让数值接收一直等。
                db.execute(text("SET LOCAL lock_timeout = '250ms'"))
            _insert(db, WinccAlarmLog.__table__, self.history.values())
            _insert(db, WinccAlarm.__table__, self.current.values())
            for src, version, order, keys, now in self.ready:
                db.execute(
                    update(WinccAlarm)
                    .where(
                        WinccAlarm.source == src, WinccAlarm.version == version,
                        WinccAlarm.closed_at.is_(None), WinccAlarm.packet_order < order,
                        WinccAlarm.key.not_in(keys),
                    )
                    .values(closed="sync", closed_at=now, packet_order=order)
                )
                db.merge(AppSetting(key=CHECKPOINT + src, value=dict(version=version, order=order.hex(), keys=list(keys))))
                db.flush()
            db.commit()
        self.history.clear()
        self.current.clear()
        self.ready.clear()


def _delete_batches(db, table, ids, query):
    # 保留期突然缩短时，剩下的留到下一分钟。
    for _ in range(MAX_BATCHES):
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SET LOCAL lock_timeout = '250ms'"))
        result = db.execute(delete(table).where(ids.in_(query.limit(DELETE_BATCH))))
        db.commit()
        if result.rowcount < DELETE_BATCH:
            break


def cleanup(db, now, days, source_version):
    a, h = WinccAlarm.__table__.c, WinccAlarmLog.__table__.c
    _delete_batches(
        db, WinccAlarm.__table__, tuple_(a.source, a.key),
        select(a.source, a.key).where(a.closed_at < now - 7 * DAY * 1000),
    )
    _delete_batches(db, WinccAlarmLog.__table__, h.id, select(h.id).where(h.at < now - days * DAY * 1000))
    # 每路只定位一次分界点。删除来源后历史仍受上限约束。
    for source in db.scalars(select(WinccSource)).all():
        src = source.code
        # 删除或换密钥后，旧的未恢复记录不会再有恢复包。
        stale = select(a.source, a.key).where(a.source == src, a.closed_at.is_(None))
        if not source.deleted and source.key_enc:
            stale = stale.where(a.version != source_version(source))
        _delete_batches(db, WinccAlarm.__table__, tuple_(a.source, a.key), stale)
        cutoff = db.execute(
            select(h.at, h.id).where(h.source == src).order_by(h.at.desc(), h.id.desc()).offset(MAX_HISTORY).limit(1)
        ).first()
        if cutoff:
            _delete_batches(
                db, WinccAlarmLog.__table__, h.id,
                select(h.id).where(h.source == src, tuple_(h.at, h.id) <= tuple_(*cutoff)),
            )
