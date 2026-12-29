"""独立的单写入者。接收线程只收 UDP，不向采集机发任何数据。"""

import base64
import errno
import hashlib
import logging
import os
import signal
import socket
import subprocess
import threading
import time
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from ipaddress import IPv4Address
from pathlib import Path

from cryptography.exceptions import InvalidTag
from sqlalchemy import delete, select, text
from sqlalchemy.exc import SQLAlchemyError

from .. import audit, secretbox
from ..db import SessionLocal
from ..models import WinccEvent, WinccPoint, WinccPointTable, WinccSource
from . import faults, protocol, reports
from .store import DAY, expected, history, minute_of, period_mask, settings

log = logging.getLogger("wincc")
FIREWALL_POOL = ThreadPoolExecutor(max_workers=1, thread_name_prefix="wincc-firewall")
# 报表可能要等 AI 几分钟，不能和报警排同一个队
REPORT_POOL = ThreadPoolExecutor(max_workers=1, thread_name_prefix="wincc-reports")


def millis():
    return time.time_ns() // 1_000_000


def source_version(source):
    # 只存配置摘要，重启或网页端先看到新配置时也能识别过期的实时记录。
    return hashlib.sha256(f"{source.allowed_ip}:{source.key_enc}".encode()).hexdigest()


def state(live, now):
    if not live.get("last_at"):
        return "never"
    if now - live["last_at"] > 15000:
        return "offline"
    if now - live.get("beat_at", 0) <= 15000 and live.get("opc") in ("connecting", "error"):
        return "opc_error"
    if "sample_at" not in live or now - live["sample_at"] > max(5000, 3 * live.get("period_ms", 1000)):
        return "stale"
    return "online"


class Receiver:
    def __init__(self, now=None):
        self.store = history()
        self.sources = {}
        self.tables = {}
        self.parts = {}
        self.waiting = deque(maxlen=16384)  # 5000 点每秒时，够等 30 秒后重发的点表
        self.pending = {}
        self.seen = defaultdict(dict)
        self.counts = defaultdict(lambda: defaultdict(int))
        self.limits = {}
        self.live = self.store.live()
        self.passive = self.live.pop("", {}).get("arrivals", {})
        self.published = self.passive.copy()
        self.events = []
        self.faults = faults.FaultBuffer()
        self.candidates = {}
        self.changes = self.store.period_history()
        self.low = False
        self.reload()
        # 重启后恢复滚动窗口和去重位图，不加载全部历史值。
        with self.store.engine.connect() as c:
            for start, end in self._windows(now or millis()):
                for t, pid, mask in c.execute(
                    text(f"SELECT t,pid,mask FROM {self.store.prefix}sec WHERE t>=:start AND t<:end"),
                    dict(start=start, end=end),
                ):
                    if pid in self.owners:
                        self.seen[t][pid] = mask
                        self.counts[self.owners[pid]][t] += mask.bit_count()

    def _windows(self, now):
        # 每个采集机按自己的时钟保留最近一小时位图。合并重叠窗口，
        # 避免某台慢了几天就把全厂几天的历史全部读进内存。
        starts = []
        for src in self.sources:
            live = self.live[src]
            anchor = live.get("sample", now) + max(0, now - live.get("sample_at", now))
            starts.append(minute_of(anchor // 1000 - 3600))
        windows = []
        for start in sorted(set(starts)):
            if windows and windows[-1][1] >= start:
                windows[-1] = (windows[-1][0], start + 3660)
            else:
                windows.append((start, start + 3660))
        return windows

    def reload(self):
        with SessionLocal() as db:
            self.cfg = settings(db)
            sources = {}
            self.registered = {}
            self.by_ip = defaultdict(list)
            for s in db.scalars(select(WinccSource).where(~WinccSource.deleted)):
                self.registered[s.code] = s.allowed_ip
                if not s.enabled:
                    continue
                key = secretbox.decrypt(s.key_enc) if s.key_enc else None
                if key and s.allowed_ip:
                    ip, raw_key = str(IPv4Address(s.allowed_ip)), base64.b64decode(key)
                    old = self.sources.get(s.code)
                    # 没改过的来源沿用原来的 Opener，否则每 5 秒重载都会忘掉防重放记录
                    same = old and old[0] == ip and old[1].key == raw_key
                    sources[s.code] = old if same else (ip, protocol.Opener(raw_key, s.code))
                    self.by_ip[ip].append(s.code)
                    item = self.live.setdefault(s.code, {"values": {}})
                    version = source_version(s)
                    if item.get("version", version) != version:
                        item.clear()
                        item["values"] = {}
                    item["version"] = version
            # 停用或无密钥的来源也可能与其他来源共用 IP，只记录到包时间。
            passive_ips = {ip for code, ip in self.registered.items() if ip and code not in sources}
            self.passive = {ip: self.passive.get(ip) for ip in passive_ips}
            if sources != self.sources:
                self.waiting.clear()
                self.parts.clear()
            # 同 IP 的两路也可能只删除一路，不能依赖套接字重绑来清理。
            replaced = {src for src in self.sources.keys() & sources.keys() if self.sources[src] != sources[src]}
            removed = (self.live.keys() - sources.keys()) | replaced
            if removed:
                self.faults.remove(removed)
                if self.pending:
                    self.flush(millis(), force=True)
                self.store.remove_live(removed)
                for code in removed:
                    if code not in replaced:
                        self.live.pop(code)
                    self.counts.pop(code, None)
                # 删除前已确认、还没到下一次 tick 的事件保留在历史中，不再通知。
                finished = [WinccEvent(**e) for e in self.events if e["source"] in removed]
                if finished:
                    db.add_all(finished)
                    db.commit()
                    self.events = [e for e in self.events if e["source"] not in removed]
            self.sources = sources
            previous_limits = self.limits
            self.owners = {}
            self.limits = {}
            for pid, src, alarm, lo, hi, low_s, high_s in db.execute(
                select(
                    WinccPoint.id,
                    WinccPoint.source,
                    WinccPoint.alarm,
                    WinccPoint.lo,
                    WinccPoint.hi,
                    WinccPoint.lo_delay,
                    WinccPoint.hi_delay,
                ).where(WinccPoint.active, WinccPoint.source.in_(sources))
            ):
                self.owners[pid] = src
                if alarm:
                    self.limits[pid] = lo, hi, low_s, high_s
            for pid in list(self.candidates):
                if self.limits.get(pid) != previous_limits.get(pid) or self.owners.get(pid) in removed:
                    del self.candidates[pid]
            # 停用的点仍可查询历史，但不再刷新实时值或报警。
            for item in self.live.values():
                for field in ("values", "alarms"):
                    if field in item:
                        item[field] = {
                            k: v
                            for k, v in item[field].items()
                            if int(k) in (self.owners if field == "values" else self.limits)
                        }
                for key, direction in list(item.get("alarms", {}).items()):
                    pid = int(key)
                    limits = self.limits[pid]
                    if direction == "normal":
                        del item["alarms"][key]
                    elif previous_limits.get(pid, ())[:2] != limits[:2]:
                        value = item["values"].get(key, [None])[0]
                        limit = limits[1] if direction == "hi" else limits[0]
                        if limit is None or (
                            value is not None and (value <= limit if direction == "hi" else value >= limit)
                        ):
                            del item["alarms"][key]
            if not self.tables:
                for table in db.scalars(select(WinccPointTable)):
                    self.tables[table.source, table.version] = {int(k): v for k, v in table.mapping.items()}

    def _table(self, p, now):
        key = p.source, p.version
        live = self.live[p.source]
        latest = live.get("table_order", [-1, -1])
        order = [p.session, p.seq]
        # 补发旧表只用于解释历史。同一个 CRC 也可能在类型改回原值后再次成为最新版。
        old_session = str(p.session) in live.get("beat_seq", {}) and p.session != live.get("beat_session")
        current = (
            not p.flags and not old_session and (order >= latest or p.session == live.get("beat_session") != latest[0])
        )
        if key in self.tables and (not current or live.get("table_version") == p.version):
            if current:
                live["table_order"] = order
            return True
        if len(self.parts) >= 64 and (key, p.session, p.flags) not in self.parts:
            return False
        part_key = (key, p.session, p.flags)
        _, total, chunks = self.parts.setdefault(part_key, (now, p.total, {}))
        if total != p.total:
            return False
        chunks[p.part] = p.points
        if len(chunks) != total:
            return True
        del self.parts[part_key]
        points = [item for chunk in chunks.values() for item in chunk]
        if (
            len({x[0] for x in points}) != len(points)
            or len({x[2] for x in points}) != len(points)
            or protocol.table_version(points) != p.version
        ):
            return False
        with SessionLocal() as db:
            known = {r.item_id: r for r in db.scalars(select(WinccPoint).where(WinccPoint.source == p.source))}
            changed = {}
            for _, kind, item, alias, unit in points:
                if item not in known:
                    known[item] = WinccPoint(
                        source=p.source,
                        item_id=item,
                        alias=alias,
                        unit=unit,
                        kind="bool" if kind == 2 else "number",
                        decimals=0 if kind == 2 else 2,
                    )
                    db.add(known[item])
                elif current:
                    new_kind = "bool" if kind == 2 else "number"
                    point = known[item]
                    if point.kind != new_kind:
                        changed[point.id] = [point.kind, new_kind]
                        point.kind = new_kind
            db.flush()
            mapping = {i: known[item].id for i, _, item, _, _ in points}
            if key not in self.tables:
                db.add(WinccPointTable(source=p.source, version=p.version, mapping=mapping))
            audit.log(
                db,
                user_id=None,
                action="import",
                entity="wincc_point_table",
                entity_id=p.source,
                new=dict(version=p.version, points=mapping, kinds=changed),
            )
            db.commit()
            self.owners.update({r.id: p.source for r in known.values() if r.active})
        if current:
            live.update(table_order=order, table_version=p.version, table_size=len(mapping))
        self.tables[key] = mapping
        old, self.waiting = self.waiting, deque(maxlen=self.waiting.maxlen)
        for received, packet in old:
            if now - received <= 60000:
                if (packet.source, packet.version) == key:
                    self._data(packet, received, buffered_ms=now - received)
                else:
                    self.waiting.append((received, packet))
        return True

    def receive(self, raw, ip, now):
        # 只更新登记来源的固定字段，不按来包 IP、代号或内容分配记录。
        if ip in self.passive:
            self.passive[ip] = now
        peers = self.by_ip.get(ip, ())
        for code in peers:
            self.live[code]["packet_at"] = now
        if not raw.startswith(b"MWC4"):
            for code in peers:
                self.live[code]["rejected"] = (now, "old", "")
            return False
        if len(raw) < 5 or not 65 <= raw[4] <= 90:
            return False
        src = chr(raw[4])
        if self.registered.get(src) != ip:
            for code in peers:
                self.live[code]["rejected"] = (now, "code", src)
            if src in self.sources:
                self.live[src]["rejected"] = (now, "ip", ip)
            return False
        auth = self.sources.get(src)
        if not auth or not protocol.MIN_PACKET <= len(raw) <= protocol.MAX_PACKET:
            return False
        try:
            p = auth[1].open(raw)
        except ValueError as exc:
            if isinstance(exc.__cause__, InvalidTag):
                self.live[src]["rejected"] = (now, "key", "")
            return False
        live = self.live[src]
        if p.type in (protocol.ALARM, protocol.ALARM_STATUS):
            return self.faults.receive(p, live, now)
        if p.type == protocol.TABLE:
            if not self._table(p, now):
                return False
        elif p.type == protocol.HEARTBEAT:
            hb = p.heartbeat
            # 同一会话的旧序号永不续命。时钟回拨重启时，原会话静默一分钟后允许较小的新会话。
            session = live.get("beat_session", -1)
            recent = live.setdefault("beat_seq", {})
            if p.seq <= recent.get(str(p.session), 0):
                return False
            if p.session < session and now - live.get("session_at", 0) < 60000:
                return False
            if p.session != session and str(p.session) in recent:
                return False
            recent[str(p.session)] = p.seq
            if len(recent) > 32:
                del recent[next(iter(recent))]
            period = hb.get("period_ms", live.get("period_ms", 1000))
            if type(period) is not int or period not in (1000, 2000, 5000, 10000):
                period = live.get("period_ms", 1000)
            if live.get("period_ms", 1000) != period:
                for pid in list(self.candidates):
                    if self.owners.get(pid) == src:
                        del self.candidates[pid]
            if not self.changes[src] or live.get("period_ms") != period:
                self.store.save_period(src, p.sent_ms // 1000, period // 1000)
                self.changes = self.store.period_history()
            live.update(beat_session=p.session, session_at=now, period_ms=period)
            live.update(
                beat_at=now,
                opc=hb["state"],
                protocol=hb["protocol"],
                error=hb.get("error", ""),
                good=hb["good"],
                points=hb["points"],
            )
        elif not self._data(p, now):
            return False
        if not p.flags:
            live["clock_offset"] = p.sent_ms - now
            if p.session == live.get("beat_session"):
                live["session_at"] = now
            live["last_at"] = now
        return True

    def _data(self, p, now, buffered_ms=0):
        days = self.cfg["sec_days"]
        live = self.live[p.source]
        if p.sample_ms > now + 300000:
            live["clock_error"] = (
                f"Clock ahead: sample is {p.sample_ms - now} ms ahead of server (limit 300000 ms). Data rejected."
            )
            live["rejected"] = (now, "clock", "")
            if not p.flags:
                live["clock_offset"] = p.sent_ms - now
            return False
        if p.sample_ms < 0 or (days and p.sample_ms < now - days * DAY * 1000):
            return False
        if not p.flags:
            live.pop("clock_error", None)
        mapping = self.tables.get((p.source, p.version))
        if mapping is None:
            self.waiting.append((now, p))
            return True
        sec = p.sample_ms // 1000
        t = minute_of(sec)
        pos = sec - t
        bit = 1 << pos
        seen = self.seen[t]
        values = live["values"]
        batch = self.pending.get((t, p.source))
        for i, kind, quality, _, number in p.values:
            pid = mapping.get(i)
            if pid not in self.owners:
                continue
            mask = seen.get(pid, 0)
            if mask & bit:
                continue
            seen[pid] = mask | bit
            self.counts[p.source][t] += 1
            value = number if kind else None
            ident = str(pid)
            previous = values.get(ident)
            # 未落库时服务重启，同一秒仍沿用上次发布的值。
            if previous and previous[2] // 1000 == sec:
                value = previous[0]
            if batch is None:
                # 用首包把采集机的分钟末换算到服务器时钟，避免慢钟让每一秒都触发一次晚到合并。
                # 补发包沿用已知时差，冻结这一批的截止时间，后面的包不能无限延期。
                offset = live.get("clock_offset", 0) if p.flags else p.sent_ms - now
                due = (t + 70) * 1000 - offset if p.sent_ms >= p.sample_ms else (t + 70) * 1000
                batch = self.pending[t, p.source] = (min(due, now + 70000), {})
            batch[1].setdefault(pid, {})[pos] = value
            if p.flags or (previous and previous[2] // 1000 >= sec):
                continue
            values[ident] = [value, quality, p.sample_ms]
            if p.sample_ms > live.get("sample", -1):
                # 断线不足一小时仍计丢失。小时窗口完全断空后，从下一次新数据重新起算。
                if "sample_at" not in live or now - live["sample_at"] >= 3600000:
                    live["window_start"] = sec
                live.update(sample=p.sample_ms, sample_at=now)
            # 比较同一台采集机的时间，不能用服务器时钟判断采样是否过期。
            window = max(5000, 3 * live.get("period_ms", 1000))
            if pid in self.limits and max(live["sample"], p.sent_ms) - p.sample_ms + buffered_ms <= window:
                self._alarm(live, p.source, pid, value, p.sample_ms)
        return True

    def _alarm(self, live, src, pid, value, at):
        if value is None:
            return
        lo, hi, low_s, high_s = self.limits[pid]
        alarms = live.setdefault("alarms", {})
        ident = str(pid)
        previous = alarms.get(ident, "normal")
        event = "hi" if hi is not None and value > hi else "lo" if lo is not None and value < lo else "normal"
        if event == "normal" and previous != "normal":
            limit = hi if previous == "hi" else lo
            if limit is not None:
                margin = ((hi - lo) if hi is not None and lo is not None and hi > lo else abs(limit)) * 0.01
                if (previous == "hi" and value > hi - margin) or (previous == "lo" and value < lo + margin):
                    event = previous
        if event == previous:
            self.candidates.pop(pid, None)
            return
        duration = None
        if event != "normal":
            # 短暂丢包、坏质量不打断计时，只有越限好样本才能确认。
            # 直接跳到另一侧越限时，旧报警留到新方向确认，中途回到界限内才会发恢复。
            candidate, first, last = self.candidates.get(pid, (event, at, at))
            if candidate != event or at - last > max(5000, 3 * live.get("period_ms", 1000)):
                first = at
            self.candidates[pid] = event, first, at
            duration = (at - first) // 1000
            if duration < (high_s if event == "hi" else low_s):
                return
        self.candidates.pop(pid, None)
        if event == "normal":
            alarms.pop(ident, None)
        else:
            alarms[ident] = event
        self.events.append(
            dict(
                kind=event,
                source=src,
                point_id=pid,
                value=value,
                limit={"hi": hi, "lo": lo}.get(event),
                at=at,
                duration_s=duration,
            )
        )

    def flush(self, now, force=False):
        ready = [key for key, (due, _) in self.pending.items() if force or due <= now]
        if ready:
            batches = defaultdict(dict)
            for key in ready:
                batches[key[0]].update(self.pending[key][1])
            masks = self.store.merge(batches, self.owners, self.changes)
            for key in ready:
                del self.pending[key]
            for (t, pid), mask in masks.items():
                self.seen[t][pid] = mask
        windows = self._windows(now)
        pending_minutes = {t for t, src in self.pending}
        for t in list(self.seen):
            if t not in pending_minutes and not any(start <= t < end for start, end in windows):
                del self.seen[t]
                for counts in self.counts.values():
                    counts.pop(t, None)
        while self.waiting and self.waiting[0][0] < now - 60000:
            self.waiting.popleft()
        # 点表每 30 秒重发，允许跨多轮拼齐。未识别的数据仍只等 60 秒。
        self.parts = {k: v for k, v in self.parts.items() if now - v[0] <= 300000}

    def completeness(self, src, sec, points):
        if not points:
            return 0.0
        live = self.live[src]
        if "sample_at" not in live:
            return 0.0
        # 用最新样本加服务器经过的时间估计当前采样时刻，慢钟、快钟都不影响分母。
        end = (live["sample"] + max(0, sec * 1000 - live["sample_at"])) // 1000 + 1
        start = max(live.get("window_start", end - 3600), end - 3600)
        got = 0
        changed = {t: step for t, step in self.changes[src] if step > 1 and start - 60 < t < end}
        for t, n in self.counts[src].items():
            if start <= t and t + 60 <= end and t not in changed:
                got += n
            elif t < end and t + 60 > start:
                bits = (1 << min(60, end - t)) - (1 << max(0, start - t))
                bits &= period_mask(changed.get(t, 1))
                got += sum(
                    (mask & bits).bit_count() for pid, mask in self.seen[t].items() if self.owners.get(pid) == src
                )
        return min(1.0, got / max(1, expected(self.changes[src], start, end) * points))

    def tick(self, now):
        self.flush(now)
        for src in self.sources:
            live = self.live[src]
            live["receiver_at"] = now
            online = state(live, now) not in ("offline", "never")
            if live.get("connected", False) != online:
                self.events.append(dict(source=src, kind="online" if online else "offline", at=now))
            live["connected"] = online
            points = live.get("points") or live.get("table_size") or sum(s == src for s in self.owners.values())
            live["completeness"] = self.completeness(src, now // 1000, points)
        # 没有可接收的来源时，用空代号发布接收服务心跳。
        publish = self.live
        if not publish or self.passive != self.published:
            publish = self.live | {"": {"receiver_at": now, "arrivals": self.passive}}
            self.published = self.passive.copy()
        self.store.save_live(publish)
        if self.events:
            with SessionLocal() as db:
                db.add_all(WinccEvent(**event) for event in self.events)
                db.commit()
            events, self.events = self.events, []
            self._notify(events)
        self.faults.expire(now)
        self.flush_faults()

    def flush_faults(self):
        if self.faults.overflow:
            log.warning("WinCC 故障消息缓冲已满，本轮拒收 %d 包", self.faults.overflow)
            self.faults.overflow = 0
        try:
            self.faults.flush()
        except Exception as exc:
            log.error("WinCC 故障消息写入失败（%s），下次重试", reason(exc))

    def _notify(self, events):
        # 事件已落库，读取机器人配置或排队失败都不能打断接收；异常原文可能含凭据。
        try:
            reports.notify(events, self.cfg)
        except Exception as exc:
            log.warning("WinCC 报警通知失败（%s）", type(exc).__name__)

    def cleanup(self, now):
        with SessionLocal() as db:
            db.execute(delete(WinccEvent).where(WinccEvent.at < now - 365 * DAY * 1000))
            db.commit()
            try:
                faults.cleanup(db, now, self.cfg["alarm_days"], source_version)
            except Exception as exc:
                log.error("WinCC 故障消息清理失败（%s）", reason(exc))
        if not self.sources:
            return
        low, removed = self.store.cleanup(now // 1000, self.cfg)
        if low and not self.low:
            log.warning("WinCC 数据盘剩余空间低于 15 GB")
            self._notify([dict(kind="disk", source="MICA")])
        if removed or low != self.low:
            with SessionLocal() as db:
                audit.log(
                    db,
                    user_id=None,
                    action="cleanup",
                    entity="wincc_history",
                    entity_id=now,
                    new=dict(low_space=low, removed=removed),
                )
                db.commit()
        self.low = low


def firewall(port, ips):
    """仅 WinSW 服务启用。固定脚本、固定规则名，参数来自已验证的整数和单个 IP。"""
    if os.name == "nt" and os.getenv("WINCC_SERVICE") == "1":
        script = Path(__file__).resolve().parents[3] / "deploy/windows/wincc-firewall.ps1"
        subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script),
                "-Port",
                str(port),
                "-Sources",
                ",".join(ips) or "none",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=30,
        )


def reason(exc):
    """只输出固定诊断和错误码，异常原文可能包含 SQL 参数、文件路径或密钥。"""
    if isinstance(exc, SQLAlchemyError):
        origin = getattr(exc, "orig", None)
        code = getattr(origin, "sqlstate", None)
        return f"数据库操作失败（{type(origin).__name__}，SQLSTATE {code or '未知'}）"
    if isinstance(exc, subprocess.CalledProcessError):
        return f"防火墙脚本退出码 {exc.returncode}"
    if isinstance(exc, subprocess.TimeoutExpired):
        return "防火墙脚本执行超时"
    if isinstance(exc, OSError):
        return {
            errno.EADDRINUSE: "UDP 端口已被占用",
            errno.EACCES: "访问被拒绝",
            errno.ENOSPC: "磁盘空间不足",
            errno.ENOENT: "程序或文件不存在",
        }.get(exc.errno, f"系统错误码 {exc.errno}")
    if isinstance(exc, ValueError):
        return "配置或数据格式无效"
    frame = exc.__traceback__
    if frame:
        while frame.tb_next:
            frame = frame.tb_next
        return f"内部错误，{frame.tb_frame.f_code.co_name} 第 {frame.tb_lineno} 行"
    return "接收循环内部错误"


class Firewall:
    """串行调用 PowerShell，执行超时也不阻塞 UDP。配置变化后优先应用最新规则。"""

    def __init__(self):
        self.job = self.target = None
        self.retry_at = 0

    def sync(self, now, target):
        if self.job is not None:
            if not self.job.done():
                return
            try:
                self.job.result()
            except Exception as exc:
                log.error("WinCC 防火墙更新失败（%s，%s），继续接收，3 分钟后重试", type(exc).__name__, reason(exc))
                self.retry_at = now + 180000
            self.job = None
        if self.target != target or (self.retry_at and now >= self.retry_at):
            self.target = target
            self.retry_at = 0
            self.job = FIREWALL_POOL.submit(firewall, *target)


def open_socket(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
        sock.bind(("", port))
        sock.settimeout(0.25)
        return sock
    except Exception:
        sock.close()
        raise


def _status(value):
    # 看门狗只读状态和修改时间，不包含位号、IP 或密钥。
    path = os.getenv("WINCC_STATUS")
    if path:
        try:
            temp = Path(path).with_suffix(".tmp")
            temp.write_text(value, encoding="ascii")
            temp.replace(path)
        except OSError:
            log.warning("WinCC 看门狗状态文件写入失败")


def run(stop):
    receiver = Receiver()
    rules = Firewall()
    sock = bound = job = None
    reload_at = publish_at = maintenance_at = 0
    try:
        while not stop.is_set():
            now = millis()
            if now >= reload_at:
                receiver.reload()
                reload_at = now + 5000
                ips = sorted({ip for ip, _ in receiver.sources.values()})
                port = receiver.cfg["port"]
                rules.sync(now, (port, ips))
                if bound != (port, ips):
                    if sock:
                        sock.close()
                        sock = None
                        receiver.flush(now, force=True)
                    if ips:
                        sock = open_socket(port)
                        publish_at = 0
                        maintenance_at = 0
                    bound = port, ips
                    _status("running" if ips else "idle")
            if now >= publish_at:
                receiver.tick(now)
                publish_at = now + (1000 if sock else 10000)
            if not sock:
                if now >= maintenance_at:
                    receiver.cleanup(now)
                    maintenance_at = now + 60000
                stop.wait(1)
                continue
            if now >= maintenance_at:
                receiver.cleanup(now)
                _status("disk" if receiver.low else "running")
                if not job or job.done():
                    job = REPORT_POOL.submit(reports.run_due)
                maintenance_at = now + 60000
            try:
                raw, address = sock.recvfrom(65535)
            except TimeoutError:
                continue
            receiver.receive(raw, address[0], millis())
    finally:
        if sock:
            sock.close()
        receiver.flush_faults()
        receiver.flush(millis(), force=True)


def main():
    # httpx 的 INFO 日志包含请求地址，飞书机器人地址不能进日志。
    logging.basicConfig(level=logging.WARNING)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM, getattr(signal, "SIGBREAK", signal.SIGINT)):
        signal.signal(sig, lambda *_: stop.set())
    while not stop.is_set():
        try:
            run(stop)
        except Exception as exc:
            # 开机时网页可能还在做迁移，数据库断开也要能自行恢复。异常不打印含参数的 SQL。
            _status("error")
            log.error("WinCC 接收失败（%s，%s），5 秒后重试", type(exc).__name__, reason(exc))
            stop.wait(5)
