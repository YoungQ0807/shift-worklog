"""AI 定期报表：日报 / 周报 / 月报（用户 2026-12-15）。

- 每种报表单独一个开关（默认关；近期不想要哪种就关掉哪种）、生成时间、语言、要不要发到飞书。
- 每个有班组的车间各出一份，范围 = 整个车间；统计和写法和页面上的「AI 工作量分析」完全一样（analysis.run_report）。
- 日报 = 昨天（按班次日期：前天 23:00 到昨天 23:00），每天到点生成；周报 = 上周一到周日，每周一到点生成；
  月报 = 上个月，每月 1 号到点生成。
- 定时任务每 5 分钟看一次：到点了、这一期还没有报告（不论成功失败）就生成一份。只补最近一期，
  服务器停了几天不会一下补出好几份；失败的不自动重试（页面上点「重试」，成功后照样发飞书）。
- 页面上有别的分析正在跑时这一轮跳过，5 分钟后再来。

服务器负担：每个车间日报每天 1 次、周报每周 1 次、月报每月 1 次 AI 调用（+ 同样次数的飞书消息），
算统计是一次查询，几秒钟；不新增大表（每份报告一行，和手动分析一样）。
"""

import logging
from datetime import date, datetime, time as dtime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import ai_terms, analysis, feishu, llm_config, server_address
from .analysis_html import LABELS
from .db import SessionLocal
from .models import AiReport, AppSetting, Department, Team
from .schedule_service import local_now

log = logging.getLogger("report_schedule")
KEY = "report_schedule"
KINDS = feishu.AI_TOPICS
DEFAULT_TIME = "07:30"
DEFAULT_ONE = {"enabled": False, "time": DEFAULT_TIME, "lang": "zh", "feishu": False}

KIND_LABEL = {
    "daily": {"zh": "日报", "sr": "Dnevni izveštaj", "en": "Daily report"},
    "weekly": {"zh": "周报", "sr": "Nedeljni izveštaj", "en": "Weekly report"},
    "monthly": {"zh": "月报", "sr": "Mesečni izveštaj", "en": "Monthly report"},
    "manual": {"zh": "AI 工作量分析", "sr": "AI analiza opterećenja", "en": "AI workload analysis"},
}
TEXT = {
    "tasks": {"zh": "任务", "sr": "Zadaci", "en": "Tasks"},
    "done": {"zh": "完成", "sr": "Završeno", "en": "Done"},
    "open": {"zh": "未完成", "sr": "Otvoreno", "en": "Open"},
    "overdue": {"zh": "超时", "sr": "Kasni", "en": "Overdue"},
    "handovers": {"zh": "移交", "sr": "Predaje", "en": "Handovers"},
    "link": {"zh": "查看完整报告（内网）", "sr": "Ceo izveštaj (interna mreža)", "en": "Full report (internal network)"},
    "failed": {"zh": "生成失败，请在系统里点「重试」：", "sr": "Izveštaj nije napravljen; u sistemu izaberite „Pokušaj ponovo”:",
               "en": "The report failed; choose “Retry” in the system:"},
    "empty": {"zh": "这一期没有任务记录，没有生成报告。", "sr": "U ovom periodu nema zadataka; izveštaj nije napravljen.",
              "en": "No tasks in this period; no report was made."},
    "test_title": {"zh": "测试消息", "sr": "Probna poruka", "en": "Test message"},
    "test_body": {"zh": "飞书机器人设置好了，以后定期报表会发到这个群。", "sr": "Feishu bot je podešen; periodični izveštaji stižu u ovu grupu.",
                  "en": "The Feishu bot is set up; scheduled reports will be posted to this group."},
}
LEVEL_MARK = {"good": "✅", "warn": "⚠️", "bad": "❌"}


# ---------- 设置 ----------

def _valid_time(v) -> str:
    try:
        return datetime.strptime(str(v), "%H:%M").strftime("%H:%M")
    except ValueError:
        return DEFAULT_TIME


def settings(db: Session) -> dict:
    row = db.get(AppSetting, KEY)
    raw = row.value if row is not None and isinstance(row.value, dict) else {}
    out = {}
    for k in KINDS:
        v = raw.get(k) if isinstance(raw.get(k), dict) else {}
        out[k] = {
            "enabled": bool(v.get("enabled", False)),
            "time": _valid_time(v.get("time", DEFAULT_TIME)),
            "lang": v.get("lang") if v.get("lang") in ("zh", "sr", "en") else "zh",
            "feishu": bool(v.get("feishu", False)),
        }
    return out


def save(db: Session, value: dict) -> dict:
    new = {k: {**DEFAULT_ONE, **(value.get(k) or {})} for k in KINDS}
    row = db.get(AppSetting, KEY)
    if row is None:
        db.add(AppSetting(key=KEY, value=new))
    else:
        row.value = new
    db.flush()
    return settings(db)


# ---------- 哪一期 ----------

def due_period(kind: str, at: str, now: datetime) -> tuple[date, date] | None:
    """此刻应该已经有的最近一期 (开始, 结束)；今天的生成时间还没到 → 上一期。"""
    h, m = map(int, at.split(":"))
    today = now.date()
    reached = now.time() >= dtime(h, m)
    if kind == "daily":
        day = today - timedelta(days=1 if reached else 2)
        return day, day
    if kind == "weekly":
        monday = today - timedelta(days=today.weekday())
        if today == monday and not reached:
            monday -= timedelta(days=7)
        return monday - timedelta(days=7), monday - timedelta(days=1)
    if kind == "monthly":
        first = today.replace(day=1)
        if today == first and not reached:
            first = (first - timedelta(days=1)).replace(day=1)
        last = first - timedelta(days=1)
        return last.replace(day=1), last
    return None


def departments_with_teams(db: Session) -> list[int]:
    return list(db.scalars(select(Department.id).where(
        Department.is_active.is_(True), Department.id.in_(select(Team.department_id))).order_by(Department.id)))


# ---------- 定时任务 ----------

def run_due(now: datetime | None = None) -> int:
    """到点的定期报表：生成并（开了的话）发飞书。返回这一轮生成的份数。"""
    now = now or local_now()
    made = 0
    with SessionLocal() as db:
        cfg = settings(db)
        if not any(c["enabled"] for c in cfg.values()) or not llm_config.current().configured:
            return 0
        todo = []
        for kind in KINDS:
            c = cfg[kind]
            if not c["enabled"]:
                continue
            start, end = due_period(kind, c["time"], now)
            for dept in departments_with_teams(db):
                exists = db.scalar(select(AiReport.id).where(
                    AiReport.kind == kind, AiReport.department_id == dept,
                    AiReport.start == start, AiReport.end == end))
                if exists is None:
                    todo.append((kind, dept, start, end, c["lang"]))
    for kind, dept, start, end, lang in todo:
        with SessionLocal() as db:
            if db.scalar(select(AiReport.id).where(AiReport.status.in_(("pending", "running")))):
                break  # 页面上有分析在跑：等下一轮
            rep = AiReport(created_by=None, kind=kind, start=start, end=end, team_id=None, department_id=dept,
                           lang=lang, status="pending", model=llm_config.current().use("analysis")[0])
            db.add(rep)
            db.commit()
            rid = rep.id
        analysis.run_report(rid)  # 同步跑完（一份最多几分钟）；成功 / 失败后由 run_report 调 after_run 发飞书
        made += 1
    return made


def after_run(db: Session, rep: AiReport) -> None:
    """定期报表生成完（成功或失败）：开了「发到飞书」就发。手动分析不发。失败只记下，不影响报告本身。"""
    if rep.kind not in KINDS or rep.feishu_status == "sent":
        return
    if settings(db)[rep.kind]["feishu"]:
        send(db, rep)


def send(db: Session, rep: AiReport) -> None:
    bots = feishu.targets(db, rep.kind)
    if not bots:
        rep.feishu_status = "not configured"
        return
    title, lines = message(db, rep)
    db.commit()  # 等飞书时释放连接
    failures = feishu.broadcast(bots, lambda config: feishu.post_message(*config, title, lines), rep.lang)
    rep.feishu_status = ", ".join(f"{name}: {error}" for name, error in failures)[:300] or "sent"
    if failures:
        log.warning("feishu report %s failed: %s", rep.id, rep.feishu_status)


# ---------- 消息内容 ----------

def _t(key: str, lang: str) -> str:
    return TEXT[key][lang]


def _base_url() -> str | None:
    host = (server_address.current() or "").split(",")[0].strip()
    return f"https://{host}" if host else None


def title_of(db: Session, rep: AiReport) -> str:
    dept = db.get(Department, rep.department_id) if rep.department_id else None
    name = (getattr(dept, f"name_{rep.lang}", None) or dept.name_zh) if dept else ""
    period = rep.start.isoformat() if rep.start == rep.end else f"{rep.start.isoformat()} ~ {rep.end.isoformat()}"
    return " ".join(x for x in (name, KIND_LABEL[rep.kind][rep.lang], period) if x)


def totals(stats: dict) -> dict:
    teams = stats.get("teams") or []
    st = lambda key: sum(t["by_status"].get(key, 0) for t in teams)
    return {
        "tasks": (stats.get("totals") or {}).get("tasks", 0),
        "done": st("done"),
        "open": st("not_started") + st("in_progress"),
        "overdue": sum(t.get("open_overdue", 0) for t in teams),
        "handovers": sum(t.get("handovers_out", 0) for t in teams),
    }


def message(db: Session, rep: AiReport) -> tuple[str, list[list[dict]]]:
    lang = rep.lang
    lab = LABELS[lang]
    text = lambda s: {"tag": "text", "text": s}
    lines: list[list[dict]] = []
    if rep.status != "done" or not rep.report_json:
        if (rep.error or "").startswith("no tasks"):
            lines.append([text(_t("empty", lang))])
        else:
            lines.append([text(_t("failed", lang) + " " + (rep.error or "")[:200])])
    else:
        r = ai_terms.report(rep.report_json, lang)
        n = totals(rep.stats or {})
        lines.append([text(" · ".join(f"{_t(k, lang)} {n[k]}" for k in ("tasks", "done", "open", "overdue", "handovers")))])
        lines.append([text(f"【{lab['summary']}】{r['summary']}")])
        if r.get("points"):
            lines.append([text(f"【{lab['points']}】")])
            lines += [[text(f"{LEVEL_MARK.get(p['level'], '•')} {p['text']}")] for p in r["points"]]
        if r.get("attention"):
            lines.append([text(f"【{lab['attention']}】")])
            lines += [[text(f"• {a['who']}：{a['reason']}" if lang == "zh" else f"• {a['who']}: {a['reason']}")]
                      for a in r["attention"]]
        if r.get("recommendations"):
            lines.append([text(f"【{lab['recommendations']}】")])
            lines += [[text(f"• [{lab[x['priority']]}] {x['text']}")] for x in r["recommendations"]]
    base = _base_url()
    if base:
        lines.append([{"tag": "a", "text": _t("link", lang), "href": f"{base}/analysis?open={rep.id}"}])
    return title_of(db, rep), lines


def send_test(db: Session, lang: str) -> None:
    bot = feishu.shared(db)
    if not bot:
        raise feishu.FeishuError("not configured")
    db.commit()
    lines = [[{"tag": "text", "text": _t("test_body", lang)}]]
    error = feishu.deliver(bot.id, bot.config, lambda config: feishu.post_message(*config, _t("test_title", lang), lines))
    if error:
        raise feishu.FeishuError(error)
