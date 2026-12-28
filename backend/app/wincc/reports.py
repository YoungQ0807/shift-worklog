"""按工厂班次日期统计，飞书调用放在接收循环之外。"""

import logging
import threading
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext

from sqlalchemy import select, update

from .. import audit, feishu, report_schedule, schedule_service, secretbox
from ..config import get_settings
from ..db import SessionLocal
from ..models import WinccBot, WinccPoint, WinccReport, WinccSource
from ..shifts import NIGHT
from . import ai
from .store import Summary, expected, history, periods

log = logging.getLogger("wincc")
LANGS = ("zh", "sr", "en")
MIN_VALID_PERCENT = 80  # 暂定，待工艺确认
LABELS = {
    "night": ("夜班", "Noćna smena", "Night shift"),
    "day": ("白班", "Dnevna smena", "Day shift"),
    "middle": ("中班", "Popodnevna smena", "Afternoon shift"),
    "online": ("上线", "Na mreži", "Online"),
    "offline": ("离线", "Van mreže", "Offline"),
    "lo": ("低限", "Donja granica", "Low limit"),
    "hi": ("高限", "Gornja granica", "High limit"),
    "normal": ("恢复正常", "Normalno", "Normal"),
    "disk": ("数据盘可用空间不足 15 GB", "Manje od 15 GB na disku", "Less than 15 GB free"),
    "stats": ("均值 / 最小 / 最大 / 最后", "Prosek / Min / Maks / Poslednja", "Avg / Min / Max / Last"),
    "run": ("运行小时 / 启动次数", "Sati rada / Pokretanja", "Run hours / Starts"),
    "last": ("最后状态", "Poslednje stanje", "Last state"),
    "on": ("开", "Uključeno", "On"),
    "off": ("关", "Isključeno", "Off"),
    "arrival": ("到达率", "Procenat primljenih uzoraka", "Sample arrival rate"),
    "valid": ("有效数据率", "Procenat važećih uzoraka", "Valid data rate"),
    "missing": ("缺测", "Nedostaju uzorci", "Missing samples"),
    "bad": ("质量异常", "Loš kvalitet podataka", "Bad data quality"),
    "none": ("无应收样本", "Nema očekivanih uzoraka", "No expected samples"),
    "insufficient": (
        "数据不足，暂不判断",
        "Nedovoljno podataka, procena je odložena",
        "Insufficient data, assessment deferred",
    ),
    "skipped": (
        "AI 总结因数据不足跳过 {n} 个测点",
        "AI rezime — broj preskočenih tačaka zbog nedovoljno podataka: {n}",
        "AI summary — points skipped due to insufficient data: {n}",
    ),
}


def period(db, report, now, scheduled=False):
    sched = schedule_service.load_schedule(db)
    if report.kind == "shift":
        day, kind = sched.prev_shift(*sched.shift_at(now))
        start, end = sched.shift_window(day, kind)
        label = f"{day} {LABELS[kind][LANGS.index(report.lang)]}"
    else:
        # 预览最近已结束的班次日，自动任务另看发送时间。
        if not scheduled:
            now = now + timedelta(days=1) if now.time() >= sched.night_start else now
        first, last = report_schedule.due_period(report.kind, report.time if scheduled else "00:00", now)
        start = sched.shift_start(first, NIGHT)
        end = sched.shift_start(last + timedelta(days=1), NIGHT)
        label = str(first) if first == last else f"{first} – {last}"
    tz = get_settings().tz
    return int(start.replace(tzinfo=tz).timestamp()), int(end.replace(tzinfo=tz).timestamp()), label


def _rows(ids, start, end):
    # 完整的小时直接读小时表。管理员设了非整点的班次时，两端读分钟。
    left = min(end, (start + 3599) // 3600 * 3600)
    right = max(left, end // 3600 * 3600)
    for name, a, b, step in (("minute", start, left, 60), ("hour", left, right, 3600), ("minute", right, end, 60)):
        if a < b:
            for r in history().rows(name, ids, a, b):
                yield r, step


def _quality(total, good, bad):
    received = good + bad
    missing = max(0, total - received)
    status = "none" if not total else "ok"
    if total and (missing or bad):
        status = "mixed" if missing and bad else "missing" if missing else "bad"
    arrival = min(1.0, received / total) if total else None
    return dict(
        expected_count=total,
        received_count=received,
        valid_count=good,
        bad_count=bad,
        missing_count=missing,
        completeness=arrival or 0.0,
        arrival_rate=arrival,
        valid_rate=min(1.0, good / total) if total else None,
        analysis_allowed=total > 0 and good * 100 >= total * MIN_VALID_PERCENT,
        quality_status=status,
    )


def preview(db, report, window=None):
    start, end, label = window or period(db, report, schedule_service.local_now())
    query = select(WinccPoint).where(WinccPoint.active, WinccPoint.id.in_(report.point_ids))
    points = {p.id: p for p in db.scalars(query)}
    # 保留上一段末秒，统计恰好在交班时启动的设备。
    previous = {r.pid: r.tail for r in history().rows("minute", points, start - 60, start)}
    grouped = {pid: Summary(previous.get(pid), start) for pid in points}
    changes = history().period_history()
    totals = {}
    for src in {p.source for p in points.values()}:
        ids = [pid for pid, p in points.items() if p.source == src]
        totals[src] = expected(changes[src], start, end)
        # 在周期变更处拆段，跨变更的小时改读两边的分钟。均值仍按有效样本数加权。
        for a, b, seconds in periods(changes[src], start, end):
            if seconds > 1 and (a, seconds) in changes[src]:
                # 变更恰在整点时也单独核对第一分钟。分钟已过期则继续使用小时表。
                if minutes := history().changed_minute(ids, a, seconds):
                    for r in minutes:
                        grouped[r.pid].add(a, r, 60, seconds)
                    a += 60
            for r, size in _rows(ids, a, b):
                grouped[r.pid].add(r._mapping["t"], r, size, seconds)
    rows = []
    for pid in report.point_ids:
        if pid not in points:
            continue
        p = points[pid]
        stats = grouped[pid]
        avg = stats.avg
        switch = p.kind == "bool"
        rows.append(
            dict(
                point_id=pid,
                kind=p.kind,
                unit=p.unit,
                name=getattr(p, "name_" + report.lang) or p.alias or p.item_id,
                avg=avg,
                min=stats.low,
                max=stats.high,
                last=stats.last,
                run_hours=stats.on_seconds / 3600 if switch and avg is not None else None,
                starts=stats.starts if switch and stats.n else None,
                **_quality(totals[p.source], stats.n, stats.bad),
            )
        )
    return dict(title=f"{report.name} · {label}", start=start * 1000, end=end * 1000, rows=rows)


def _post(config, title, texts):
    # 长报表按完整行拆分，不能把错误响应或机器人地址写入日志。
    lines, size = [], 0
    for line in texts:
        length = len(line.encode()) + 64
        if lines and size + length > 14000:
            feishu.post_message(*config, title, lines)
            lines, size = [], 0
        lines.append([dict(tag="text", text=line)])
        size += length
    if lines:
        feishu.post_message(*config, title, lines)


def _number(value, digits, lang):
    if value is None:
        return "—"
    formatted = f"{value:,.{digits}f}"
    return formatted.translate(str.maketrans(",.", ".,")) if lang == "sr" else formatted


def _line(row, digits, lang):
    i = LANGS.index(lang)
    if row["kind"] == "bool":
        last = "—" if row["last"] is None else LABELS["on" if row["last"] else "off"][i]
        hours = _number(row["run_hours"], 3, lang)
        starts = _number(row["starts"], 0, lang)
        line = f"{row['name']}   {LABELS['run'][i]} {hours} / {starts}   {LABELS['last'][i]} {last}"
    else:
        values = " / ".join(_number(row[k], digits, lang) for k in ("avg", "min", "max", "last"))
        line = f"{row['name']} {row['unit']}   {LABELS['stats'][i]} {values}"
    if "quality_status" not in row:  # 兼容旧格式的报表行
        return line
    for key in ("arrival", "valid"):
        rate = row[key + "_rate"]
        value = "—" if rate is None else _number(int(rate * 1000) / 10, 1, lang) + "%"
        line += f"   {LABELS[key][i]} {value}"
    if not row["analysis_allowed"]:
        line += "   " + LABELS["insufficient"][i]
    status = row["quality_status"]
    if status != "ok":
        for reason in ("missing", "bad") if status == "mixed" else (status,):
            line += " · " + LABELS[reason][i]
    return line


def ai_input(db, report, body):
    """本期和上一段同样长的时间一起给 AI，它才说得出变化"""
    start, end = body["start"] // 1000, body["end"] // 1000
    return ai.payload(db, report, body, preview(db, report, (2 * start - end, start, "")))


def send(db, report, user_id, window=None):
    config = feishu.config(db)
    result = "unconfigured"
    end = None
    ai_ok = None
    if config[0]:
        body = preview(db, report, window)
        end = body["end"]
        digits = dict(
            db.execute(select(WinccPoint.id, WinccPoint.decimals).where(WinccPoint.id.in_(report.point_ids))).all()
        )
        texts = [_line(row, digits[row["point_id"]], report.lang) for row in body["rows"]]
        if report.ai:
            content, names = ai_input(db, report, body)
            lang = report.lang
            db.commit()  # 等 AI 时不占着数据库连接
            skipped = len(body["rows"]) - len(names)
            if names:
                extra, ai_ok = ai.scheduled(content, names, lang)
                texts += extra
            texts.append(LABELS["skipped"][LANGS.index(lang)].format(n=skipped))
        result = "empty"
        if texts:
            try:
                _post(config, body["title"], texts)
                result = "sent"
            except feishu.FeishuError:
                result = "failed"
    audit.log(
        db,
        user_id=user_id,
        action="feishu",
        entity="wincc_report",
        entity_id=report.id,
        new=dict(result=result, period=end) | ({} if ai_ok is None else dict(ai=ai_ok)),
    )
    db.commit()
    return result


def run_due(now=None):
    now = now or schedule_service.local_now()
    with SessionLocal() as db:
        enabled = (WinccReport.enabled.is_(True), WinccReport.feishu.is_(True))
        for r in db.scalars(select(WinccReport).where(*enabled)).all():
            try:
                # 最后一分钟在结束后约 10 秒入库。
                window = period(db, r, now - timedelta(seconds=15) if r.kind == "shift" else now, True)
                end = window[1] * 1000
                if r.last_period is not None and r.last_period >= end:
                    continue
                # 发送之前先提交占位。网络超时也可能已经送达，失败后由用户决定是否手动重发。
                claimed = db.execute(
                    update(WinccReport)
                    .where(WinccReport.id == r.id, *enabled, WinccReport.last_period == r.last_period)
                    .values(last_period=end)
                ).rowcount
                if claimed:
                    db.commit()
                    send(db, r, None, window)
            except Exception:
                db.rollback()
                log.error("WinCC 定时报表生成失败")


def bot_config(row):
    url = secretbox.decrypt(row.url_enc)
    secret = secretbox.decrypt(row.secret_enc) if row.secret_enc else None
    if not url or (row.secret_enc and not secret):
        return None
    return url, secret


# 每个机器人只占一个工作线程，队列满时丢最早的待发批次，事件仍可在网页查到。
ALARM_POOL = ThreadPoolExecutor(max_workers=11, thread_name_prefix="wincc-alarms")
_queues = {}
_lock = threading.Lock()


def _deliver(key):
    while True:
        with _lock:
            if not _queues[key]:
                del _queues[key]
                return
            config, lines = _queues[key].popleft()
        try:
            _post(config, "MICA · WinCC", lines)
        except Exception:
            log.warning("WinCC 报警发送失败，机器人 %s", key)


def _enqueue(key, config, lines):
    with _lock:
        if key not in _queues:
            _queues[key] = deque(maxlen=60)
            ALARM_POOL.submit(_deliver, key)
        queue = _queues[key]
        if len(queue) == queue.maxlen:
            log.warning("WinCC 报警队列已满，机器人 %s", key)
        queue.append((config, lines))


def _matches(bot, event):
    if event["kind"] == "disk":
        return "disk" in bot.kinds
    group = "offline" if event["kind"] in ("online", "offline") else "limit"
    return group in bot.kinds and (not bot.sources or event["source"] in bot.sources)


def _alarm_line(e, lang, points, sources):
    i = LANGS.index(lang)
    kind = e["kind"]
    if kind == "disk":
        return "MICA · " + LABELS[kind][i]
    source = sources.get(e["source"]) or e["source"]
    if kind in ("online", "offline"):
        status = {
            "online": ("已恢复连接", "Veza je ponovo uspostavljena", "Connection restored"),
            "offline": ("连接中断", "Veza je prekinuta", "Connection lost"),
        }
        return f"{source} · {status[kind][i]}"
    p = points.get(e.get("point_id"))
    name = (getattr(p, "name_" + lang) or p.alias or p.item_id) if p else ""
    title = f"{source} · {name}" if name else source
    if "value" not in e:
        return f"{title} · {LABELS[kind][i]}"

    def fmt(value):
        with localcontext() as ctx:
            ctx.rounding = ROUND_HALF_UP
            text = f"{Decimal(str(value)):.{p.decimals if p else 2}f}"
        if lang == "sr":
            text = text.replace(".", ",")
        unit = p.unit.strip() if p else ""
        return text + (unit if unit in ("", "%") else " " + unit)

    value = fmt(e["value"])
    if kind == "normal":
        return (
            f"{title}：{value}，已恢复正常",
            f"{title}: {value}, ponovo u granicama",
            f"{title}: {value}, back within limits",
        )[i]
    limit, seconds = fmt(e["limit"]), e["duration_s"]
    condition = {
        "lo": ("低于低限", "ispod donje granice", "below low limit"),
        "hi": ("高于高限", "iznad gornje granice", "above high limit"),
    }[kind][i]
    if lang == "zh":
        return f"{title}：{value}，{condition} {limit}，已持续 {seconds} 秒"
    if lang == "sr":
        return f"{title}: {value}, {condition} {limit}, traje {seconds} s"
    return f"{title}: {value}, {condition} {limit} for {seconds} s"


def notify(events, cfg):
    jobs = []
    with SessionLocal() as db:
        targets = []
        if cfg["alarm_feishu"]:
            config = feishu.config(db)
            if config[0]:
                targets.append((0, config, cfg["alarm_lang"], events))
        for bot in db.scalars(select(WinccBot).where(WinccBot.enabled)):
            selected = [e for e in events if _matches(bot, e)]
            if selected and (config := bot_config(bot)):
                targets.append((bot.id, config, bot.lang, selected))
        if not targets:
            return
        sources = dict(db.execute(select(WinccSource.code, WinccSource.name)).all())
        ids = {e["point_id"] for e in events if e.get("point_id")}
        points = {p.id: p for p in db.scalars(select(WinccPoint).where(WinccPoint.id.in_(ids)))}
        for key, config, lang, selected in targets:
            jobs.append((key, config, [_alarm_line(e, lang, points, sources) for e in selected]))
    for job in jobs:
        _enqueue(*job)
