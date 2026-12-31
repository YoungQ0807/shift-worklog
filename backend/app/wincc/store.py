"""历史库。时间键用 UTC 秒；只有接收进程写，秒、分钟和小时在同一事务里更新。"""

import json
import math
import os
import re
import shutil
import struct
from collections import defaultdict
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import text

from .. import audit
from ..db import engine, make_engine
from ..models import AppSetting

DAY = 86400
LOW_SPACE = 15 * 1024**3
DEFAULTS = dict(port=5100, sec_days=7, minute_days=90, hour_days=0, alarm_days=180, alarm_feishu=False, alarm_lang="zh")
TABLES = ("sec", "minute", "hour")
DOUBLE = struct.Struct("<60d")
STATS = "avg,min,max,last,n,bad,starts,head,tail"


def settings(db):
    row = db.get(AppSetting, "wincc")
    return DEFAULTS | (row.value if row else {})


def save_settings(db, uid, rev, old, new):
    """调用方已锁住 wincc_settings_rev。接收进程下次 reload 时一起生效。"""
    db.merge(AppSetting(key="wincc_settings_rev", value=rev + 1))
    db.merge(AppSetting(key="wincc", value=new))
    audit.log(db, user_id=uid, action="update", entity="wincc_settings", entity_id=0, old=old, new=new)


def minute_of(t):
    return t - t % 60


def periods(changes, start, end):
    """来源周期按采集机时间记录到分钟。第一条心跳之前的样本沿用首个已知周期，
    没收到过心跳按 1 秒。改周期的那一分钟整体按新周期，旧分钟保留原口径。
    """
    step = changes[0][1] if changes else 1
    for at, seconds in changes:
        if at >= end:
            break
        if at > start:
            yield start, at, step
            start = at
        step = seconds
    if start < end:
        yield start, end, step


def expected(changes, start, end):
    # 左闭右开，采样对齐到周期的整数倍，不能把尚未到期的采样算丢失。
    return sum((b - 1) // step - (a - 1) // step for a, b, step in periods(changes, start, end))


@lru_cache
def period_mask(period):
    return sum(1 << pos for pos in range(0, 60, period))


def aggregate(vals, mask, period=1):
    # 周期变更的整分钟按新周期取样。秒表保留全部原始数据和去重位图。
    vals = vals[::period]
    mask &= period_mask(period)
    good = [v for v in vals if v is not None]
    n = len(good)
    starts = sum(a == 0 and b == 1 for a, b in pairwise(vals))
    return dict(
        avg=math.fsum(v / n for v in good) if n else None,
        min=min(good, default=None),
        max=max(good, default=None),
        last=good[-1] if n else None,
        n=n,
        bad=mask.bit_count() - n,
        starts=starts,
        head=vals[0],
        tail=vals[-1],
    )


class Summary:
    """滚动累计每个点的报表，月报也只在内存保留每点一组统计。"""

    def __init__(self, tail, start):
        self.tail, self.next_at = tail, start
        self.n = self.bad = self.starts = 0
        self.avg = self.low = self.high = self.last = None

        self.on_seconds = 0.0

    def add(self, t, r, step, period):
        # 秒数据已清理且旧汇总明显混入了其他周期，无法分辨好坏，按缺测处理。
        if r.n + r.bad > step // period:
            return
        # 缺测和坏值两侧不能推断开机次数。
        self.starts += r.starts + int(self.tail == 0 and r.head == 1 and self.next_at == t)
        self.next_at, self.tail = t + step, r.tail
        self.bad += r.bad
        if r.n:
            self.on_seconds += r.avg * r.n * period
            total = self.n + r.n
            self.avg = (self.avg * (self.n / total) + r.avg * (r.n / total)) if self.n else r.avg
            self.low = min(self.low, r.min) if self.n else r.min
            self.high = max(self.high, r.max) if self.n else r.max
            self.n, self.last = total, r.last


class Store:
    def __init__(self, bind):
        self.pg = bind.dialect.name == "postgresql"
        self.engine = bind
        self.prefix = "wincc." if self.pg else ""
        self.path = Path(bind.url.database).parent if not self.pg else Path.cwd()
        with bind.begin() as c:
            if self.pg:
                # 网页和接收服务有可能同时首次启动，序列化建表。
                c.exec_driver_sql("SELECT pg_advisory_xact_lock(77100073)")
                c.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS wincc")
                # 数据库账号未必能 SHOW data_directory，由安装脚本提供 PG 所在盘。
                self.path = Path(os.getenv("WINCC_DISK", "."))
            else:
                c.exec_driver_sql("PRAGMA journal_mode=WAL")
            blob = "double precision[]" if self.pg else "blob"
            stats = """avg double precision, min double precision, max double precision,
                       last double precision, n integer, bad integer, starts integer,
                       head double precision, tail double precision"""
            for table in TABLES:
                cols = f"vals {blob}, mask bigint, got integer, bad integer" if table == "sec" else stats
                suffix = " PARTITION BY RANGE(t)" if self.pg else ""
                c.exec_driver_sql(f"""CREATE TABLE IF NOT EXISTS {self.prefix}{table}
                    (t bigint, pid integer, {cols}, PRIMARY KEY(t,pid)){suffix}""")
                c.exec_driver_sql(f"CREATE INDEX IF NOT EXISTS {table}_point ON {self.prefix}{table}(pid,t)")
            # 周期记录很小，随分钟、小时表一起备份，服务重启后仍可解释旧报表。
            c.exec_driver_sql(f"""CREATE TABLE IF NOT EXISTS {self.prefix}periods
                (source text, t bigint, seconds integer NOT NULL, PRIMARY KEY(source,t))""")
            unlogged = "UNLOGGED" if self.pg else ""
            c.exec_driver_sql(f"""CREATE {unlogged} TABLE IF NOT EXISTS {self.prefix}live
                (source text PRIMARY KEY, data {"json" if self.pg else "text"})""")

    def period_history(self):
        changes = defaultdict(list)
        with self.engine.connect() as c:
            for src, t, seconds in c.exec_driver_sql(f"SELECT source,t,seconds FROM {self.prefix}periods ORDER BY t"):
                changes[src].append((t, seconds))
        return changes

    def save_period(self, src, t, seconds):
        with self.engine.begin() as c:
            c.execute(
                text(f"""INSERT INTO {self.prefix}periods(source,t,seconds) VALUES (:src,:t,:sec)
                ON CONFLICT(source,t) DO UPDATE SET seconds=excluded.seconds"""),
                dict(src=src, t=minute_of(t), sec=seconds),
            )

    def _partition(self, c, t):
        if self.pg:
            day = t // DAY
            for name in TABLES:
                # 正常写入时只查目录，不要每分钟都对父表执行 DDL。
                if c.scalar(text(f"SELECT to_regclass('wincc.{name}_{day}')")):
                    continue
                c.exec_driver_sql(f"""CREATE TABLE IF NOT EXISTS wincc.{name}_{day}
                    PARTITION OF wincc.{name} FOR VALUES FROM ({day * DAY}) TO ({(day + 1) * DAY})""")

    def _upsert(self, c, name, cols, rows):
        if not rows:
            return
        cols = cols.split(",")
        params = ",".join(":" + k for k in cols)
        changes = ",".join(f"{k}=excluded.{k}" for k in cols)
        c.execute(
            text(f"""INSERT INTO {self.prefix}{name}(t,pid,{",".join(cols)})
            VALUES (:t,:pid,{params}) ON CONFLICT(t,pid) DO UPDATE SET {changes}"""),
            rows,
        )

    def _unpack(self, vals):
        if self.pg:
            return vals
        return [None if math.isnan(v) else v for v in DOUBLE.unpack(vals)]

    def merge(self, batches, owners=None, changes=None):
        """batches[分钟][点][秒偏移] = 值或 None。收到标记与好坏分开保存。"""
        changed = defaultdict(set)
        masks = {}
        with self.engine.begin() as c:
            for day in {t // DAY for t in batches}:
                self._partition(c, day * DAY)
            for t, points in batches.items():
                old = {
                    r.pid: r
                    for r in c.execute(text(f"SELECT pid,vals,mask FROM {self.prefix}sec WHERE t=:t"), dict(t=t))
                }
                # 磁盘保护或备份恢复后可能只剩分钟行，不能拿缺失的秒覆盖汇总。
                protected = (
                    set(c.scalars(text(f"SELECT pid FROM {self.prefix}minute WHERE t=:t"), dict(t=t))) - old.keys()
                )
                cycles = {src: next(periods(entries, t, t + 60))[2] for src, entries in (changes or {}).items()}
                secs, minutes = [], []
                for pid, updates in points.items():
                    if pid in protected:
                        continue
                    prev = old.get(pid)
                    mask = initial = prev.mask if prev else 0
                    vals = self._unpack(prev.vals) if prev else [None] * 60
                    for pos, val in updates.items():
                        bit = 1 << pos
                        if not mask & bit:
                            mask |= bit
                            vals[pos] = val
                    masks[t, pid] = mask
                    if mask == initial:
                        continue
                    period = cycles.get(owners.get(pid), 1) if owners else 1
                    stats = aggregate(vals, mask, period)
                    data = vals if self.pg else DOUBLE.pack(*(math.nan if v is None else v for v in vals))
                    bad = mask.bit_count() - sum(v is not None for v in vals) if period > 1 else stats["bad"]
                    secs.append(dict(t=t, pid=pid, mask=mask, vals=data, got=mask.bit_count(), bad=bad))
                    minutes.append(dict(t=t, pid=pid, **stats))
                    changed[t - t % 3600].add(pid)
                self._upsert(c, "sec", "vals,mask,got,bad", secs)
                self._upsert(c, "minute", STATS, minutes)
            for hour, ids in changed.items():
                self._hours(c, hour, ids)
        return masks

    def _hours(self, c, hour, ids):
        # 一次扫描本小时；只重写有新数据的点。开机沿包括跨分钟连续的 0 → 1。
        where = ",".join(map(str, map(int, ids)))
        updates = ",".join(f"{k}=excluded.{k}" for k in STATS.split(","))
        c.execute(
            text(f"""
            WITH m AS (
                SELECT *, lag(t) OVER w AS prev_t, lag(tail) OVER w AS prev_tail,
                  max(CASE WHEN n>0 THEN t END) OVER (PARTITION BY pid) AS last_t,
                  sum(n) OVER (PARTITION BY pid) AS total
                FROM {self.prefix}minute WHERE t>=:h AND t<:e AND pid IN ({where})
                WINDOW w AS (PARTITION BY pid ORDER BY t)
            )
            INSERT INTO {self.prefix}hour(t,pid,{STATS})
            SELECT :h,pid,sum(avg*(1.0*n/nullif(total,0))),min(min),max(max),
                max(CASE WHEN t=last_t THEN last END),sum(n),sum(bad),
                sum(starts + CASE WHEN t=prev_t+60 AND prev_tail=0 AND head=1 THEN 1 ELSE 0 END),
                max(CASE WHEN t=:h THEN head END),max(CASE WHEN t=:e-60 THEN tail END)
            FROM m GROUP BY pid ON CONFLICT(t,pid) DO UPDATE SET {updates}
        """),
            dict(h=hour, e=hour + 3600),
        )

    def rows(self, name, ids, start, end):
        if not ids:
            return
        assert name in TABLES
        where = ",".join(map(str, map(int, ids)))
        with self.engine.connect() as c:
            result = c.execution_options(stream_results=True).execute(
                text(f"SELECT * FROM {self.prefix}{name} WHERE t>=:s AND t<:e AND pid IN ({where}) ORDER BY t"),
                dict(s=start, e=end),
            )
            yield from result

    def changed_minute(self, ids, t, period):
        """旧分钟汇总可能混入变更前的样本，有原始秒数据时按当前分钟的周期重算。"""
        rows = {r.pid: r for r in self.rows("minute", ids, t, t + 60)}
        if rows:
            for r in self.rows("sec", ids, t, t + 60):
                stats = aggregate(self._unpack(r.vals), r.mask, period)
                rows[r.pid] = SimpleNamespace(pid=r.pid, **stats)
        return rows.values()

    def trend(self, ids, start, end, step, base):
        # 范围左闭右开，按 UTC 整秒、整分钟或整小时读。
        times = list(range(start, end, step))
        series = {
            pid: dict(id=pid, t=[t * 1000 for t in times], **{k: [None] * len(times) for k in ("avg", "min", "max")})
            for pid in ids
        }
        name = {1: "sec", 60: "minute", 3600: "hour"}[base]
        counts = defaultdict(int)

        def add(pid, t, avg, low, high, count):
            if not count or not start <= t < end:
                return
            i = (t - start) // step
            dst = series[pid]
            n = counts[pid, i]
            if n:
                avg = dst["avg"][i] * (n / (n + count)) + avg * (count / (n + count))
                low, high = min(dst["min"][i], low), max(dst["max"][i], high)
            dst["avg"][i], dst["min"][i], dst["max"][i] = avg, low, high
            counts[pid, i] += count

        for r in self.rows(name, ids, minute_of(start) if base == 1 else start, end):
            if base == 1:
                for i, v in enumerate(self._unpack(r.vals)):
                    add(r.pid, r._mapping["t"] + i, v, v, v, int(v is not None))
            else:
                add(r.pid, r._mapping["t"], r.avg, r.min, r.max, r.n)
        return dict(step=step, series=list(series.values()))

    def remove_live(self, sources):
        with self.engine.begin() as c:
            c.execute(text(f"DELETE FROM {self.prefix}live WHERE source=:code"), [dict(code=s) for s in sources])

    def save_live(self, sources):
        if sources:
            with self.engine.begin() as c:
                c.execute(
                    text(f"""INSERT INTO {self.prefix}live(source,data) VALUES (:source,:data)
                    ON CONFLICT(source) DO UPDATE SET data=excluded.data"""),
                    [
                        dict(source=k, data=json.dumps(v, separators=(",", ":"), allow_nan=False))
                        for k, v in sources.items()
                    ],
                )

    def live(self):
        with self.engine.connect() as c:
            return {
                k: v if self.pg else json.loads(v)
                for k, v in c.exec_driver_sql(f"SELECT source,data FROM {self.prefix}live")
            }

    def snapshot_clocks(self, sources):
        """只读时差和周期，避免把所有来源的实时点值装进内存。"""
        offset, period = ("data->>'clock_offset'", "data->>'period_ms'") if self.pg else (
            "json_extract(data,'$.clock_offset')", "json_extract(data,'$.period_ms')")
        with self.engine.connect() as c:
            query = text(f"SELECT {offset},{period} FROM {self.prefix}live WHERE source=:src")
            for src in sources:
                delta, ms = c.execute(query, dict(src=src)).first() or (None, None)
                yield src, int(delta) if delta is not None else None, int(ms or 1000) // 1000

    def snapshot_periods(self, src, start, end, fallback):
        """只取窗口内的周期变化和前一个周期。更早的数据按首次已知周期解释。"""
        with self.engine.connect() as c:
            q = f"SELECT t,seconds FROM {self.prefix}periods WHERE source=:src"
            args = dict(src=src, a=start, b=end)
            first = c.execute(text(q + " AND t<=:a ORDER BY t DESC LIMIT 1"), args).first()
            if first is None:
                first = c.execute(text(q + " ORDER BY t LIMIT 1"), args).first()
            rows = c.execute(text(q + " AND t>:a AND t<:b ORDER BY t"), args)
            return [(start, first[1] if first else fallback), *map(tuple, rows)]

    def snapshot_seconds(self, pid, start, end):
        """按点流式展开好样本，时间单位为采集机 UTC 秒。"""
        for row in self.rows("sec", [pid], minute_of(start), end):
            t = row._mapping["t"]
            for i, value in enumerate(self._unpack(row.vals)):
                if value is not None and start <= t + i < end:
                    yield t + i, value

    def free(self):
        return shutil.disk_usage(self.path).free

    def usage(self):
        sizes = dict.fromkeys(TABLES, 0)
        with self.engine.connect() as c:
            if self.pg:
                for table in TABLES:
                    sizes[table] = int(
                        c.scalar(
                            text(f"SELECT sum(pg_total_relation_size(relid)) FROM pg_partition_tree('wincc.{table}')")
                        )
                        or 0
                    )
            else:
                for name, size in c.exec_driver_sql("SELECT name,sum(pgsize) FROM dbstat GROUP BY name"):
                    for table in TABLES:
                        if name == table or name.startswith((table + "_", "sqlite_autoindex_" + table + "_")):
                            sizes[table] += size
        return dict(disk_free=self.free(), **{k + "_bytes": v for k, v in sizes.items()})

    def cleanup(self, now, cfg):
        """按完整 UTC 日清理。每次磁盘检查额外释放最老一天，保留当日。"""
        today = now // DAY
        low = self.free() < LOW_SPACE
        removed = []
        with self.engine.begin() as c:
            for table in TABLES:
                days = cfg[table + "_days"]
                if self.pg:
                    names = c.scalars(
                        text(f"""SELECT relname FROM pg_class
                        WHERE oid IN (SELECT relid FROM pg_partition_tree('wincc.{table}'))""")
                    )
                    dates = sorted(int(n.split("_")[1]) for n in names if re.fullmatch(table + r"_\d+", n))
                else:
                    dates = list(c.scalars(text(f"SELECT DISTINCT t/{DAY} AS d FROM {table} ORDER BY d")))
                for day in dates:
                    if day >= today:
                        break
                    if not (days and day < today - days or low and table == "sec" and day == dates[0]):
                        break
                    if self.pg:
                        c.exec_driver_sql(f"DROP TABLE wincc.{table}_{day}")
                    else:
                        c.execute(
                            text(f"DELETE FROM {table} WHERE t>=:s AND t<:e"), dict(s=day * DAY, e=(day + 1) * DAY)
                        )
                    removed.append((table, day))
        return low, removed


@lru_cache
def history():
    if engine.dialect.name == "sqlite":
        return Store(make_engine("sqlite:///" + str(Path(engine.url.database).with_name("wincc.db"))))
    return Store(engine)
