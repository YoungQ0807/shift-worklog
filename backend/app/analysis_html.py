"""Render the fixed, self-contained AI workload report."""

from collections.abc import Callable
from dataclasses import dataclass
from html import escape

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
KINDS = ("fault", "maintenance", "inspection", "other")
PRIORITIES = ("high", "medium", "low")

_TRANSLATIONS = {
    "title": ("AI 工作量分析", "AI analiza opterećenja", "AI workload analysis"),
    "language": ("简体中文", "Srpski (latinica)", "English"),
    "generated": ("生成时间", "Vreme izrade", "Generated"),
    "workshop": ("车间", "Pogon", "Workshop"),
    "plant": ("全厂", "Cela fabrika", "Whole plant"),
    "team": ("班组", "Ekipa", "Team"),
    "name": ("姓名", "Ime", "Name"),
    "tasks": ("任务总数", "Ukupno zadataka", "Total tasks"),
    "rate": ("完成率", "Stopa završetka", "Completion rate"),
    "task_hours": ("任务工时", "Sati rada na zadacima", "Task hours"),
    "overtime_hours": ("加班工时", "Prekovremeni sati", "Overtime hours"),
    "no_overtime": ("这段时间没有登记加班", "U ovom periodu nema prijavljenog prekovremenog rada", "No overtime recorded in this period"),
    "open_overdue": ("未完成且超期", "Otvoreni sa prekoračenim rokom", "Open overdue"),
    "people_chart": ("人员工作量", "Opterećenje po radniku", "Workload by person"),
    "people_note": ("按任务数显示前 20 人，共 {count} 人。", "Prikazano je prvih 20 od {count} radnika po broju zadataka.", "Showing the top 20 of {count} people by task count."),
    "daily": ("每日任务趋势", "Dnevni trend zadataka", "Daily task trend"),
    "team_chart": ("班组工作量", "Opterećenje po ekipi", "Workload by team"),
    "kinds": ("任务类型占比", "Udeo po vrsti zadatka", "Task mix"),
    "fault": ("故障维修", "Kvar", "Breakdown repair"),
    "maintenance": ("计划检修", "Planirano održavanje", "Planned maintenance"),
    "inspection": ("巡查", "Obilazak", "Inspection"),
    "other": ("其他", "Ostalo", "Other"),
    "summary": ("总体情况", "Rezime", "Summary"),
    "points": ("分析要点", "Nalazi analize", "Findings"),
    "attention": ("需要关注", "Zahteva pažnju", "Needs attention"),
    "recommendations": ("改进建议", "Preporuke", "Recommendations"),
    "limitations": ("数据局限", "Ograničenja podataka", "Data limitations"),
    "good": ("良好", "Dobro", "Good"),
    "warn": ("留意", "Oprez", "Watch"),
    "bad": ("问题", "Problem", "Problem"),
    "high": ("高", "Visok", "High"),
    "medium": ("中", "Srednji", "Medium"),
    "low": ("低", "Nizak", "Low"),
    "person": ("人员", "Radnik", "Person"),
    "people": ("人员明细", "Detalji po radniku", "People detail"),
    "teams": ("班组明细", "Detalji po ekipi", "Team detail"),
    "scheduled_shifts": ("应到班次", "Planirane smene", "Scheduled shifts"),
    "present_shifts": ("实到班次", "Odrađene smene", "Present shifts"),
    "leave": ("请假", "Odsustvo", "Leave"),
    "sick": ("病假", "Bolovanje", "Sick leave"),
    "absent": ("缺勤", "Izostanak", "Absent"),
    "cover_shifts_for_other_teams": ("支援班次", "Smene u ispomoći", "Cover shifts"),
    "lead_tasks": ("带队任务", "Zadaci kao vođa", "Lead tasks"),
    "done": ("已完成", "Završeno", "Done"),
    "open": ("未完成", "Otvoreno", "Open"),
    "handed_over": ("已移交", "Predato", "Handed over"),
    "discarded": ("已废弃", "Odbačeno", "Discarded"),
    "hours_per_present_shift": ("工时／实到班次", "Sati po odrađenoj smeni", "Hours per present shift"),
    "handovers_out": ("移出", "Predato drugima", "Handovers out"),
    "handovers_in": ("移入", "Preuzeto od drugih", "Handovers in"),
    "max_handover_count": ("最多移交次数", "Najviše predaja", "Max handovers"),
    "avg_task_hours_done": ("已完成任务平均工时", "Prosečni sati završenih zadataka", "Avg. hours per completed task"),
    "tasks_without_workers": ("未分配人员的任务", "Zadaci bez radnika", "Unassigned tasks"),
    "members": ("人数", "Broj članova", "Members"),
    "tasks_per_member": ("每人任务（最少／中位／最多）", "Zadaci po radniku (min. / med. / maks.)", "Tasks per member (min / median / max)"),
    "members_present_but_no_tasks": ("在岗无任务", "Prisutni bez zadataka", "Present without tasks"),
    "hours_note": ("总任务工时按任务计一次；人员工时为每位参与者计入完整时长。", "Ukupni sati se računaju jednom po zadatku. Svakom učesniku pripisuje se puno trajanje zadatka.", "Total task hours count each task once. Each participant receives the full duration in the people figures."),
    "footer": ("数字由系统计算，分析文字由 AI 撰写。", "Brojeve izračunava sistem, a tekst analize piše AI.", "Numbers are calculated by the system; the analysis text is written by AI."),
}
LABELS = {lang: {key: values[i] for key, values in _TRANSLATIONS.items()}
          for i, lang in enumerate(("zh", "sr", "en"))}

COLORS = ("#2459a6", "#167358", "#a65412")
PEOPLE_COLUMNS = (
    "name", "team", "scheduled_shifts", "present_shifts", "leave", "sick", "absent",
    "cover_shifts_for_other_teams", "tasks", "lead_tasks", "done", "open", "handed_over",
    "discarded", "task_hours", "overtime_hours", "hours_per_present_shift", "open_overdue",
)
TEAM_COLUMNS = (
    "team", "tasks", "done", "open", "handed_over", "discarded", "handovers_out", "handovers_in",
    "open_overdue", "max_handover_count", "avg_task_hours_done", "tasks_without_workers",
    "members", "tasks_per_member", "members_present_but_no_tasks",
)

CSS = """
* { box-sizing: border-box; }
body { margin: 0; background: #f1f5fa; color: #18283e; font: 15px/1.5 system-ui, sans-serif; }
main { max-width: 1000px; margin: auto; padding: clamp(12px, 3vw, 30px); overflow-wrap: anywhere; }
header { background: #163657; color: white; border-radius: 14px; padding: clamp(16px, 4vw, 30px); }
h1, h2, h3, p { margin: 0 0 .55em; }
h1 { font-size: clamp(23px, 4vw, 35px); }
h2 { font-size: 21px; margin-top: 22px; }
h3 { font-size: 16px; }
small, footer { color: #47596d; }
footer { padding: 20px 0 0; }
.grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
@media screen and (min-width: 651px) {
  .default-sections { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 12px; }
  .default-sections > section { grid-column: 1 / -1; }
  .default-sections > [data-section="people_chart"] { grid-column: 1; grid-row: span 2; }
  .default-sections > [data-section="team_chart"],
  .default-sections > [data-section="kind_chart"] { grid-column: 2; }
}
.kpis { grid-template-columns: repeat(5, minmax(0, 1fr)); margin: 14px 0 4px; }
.card { background: white; border: 1px solid #d6e0eb; border-radius: 12px; padding: 14px; min-width: 0; }
.kpis strong { display: block; font-size: 24px; font-variant-numeric: tabular-nums; }
.legend { display: flex; flex-wrap: wrap; gap: 6px 14px; margin-bottom: 10px; font-size: 13px; }
.legend span { border-left: 9px solid var(--color); padding-left: 5px; }
.metric { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 6px; align-items: center; font-size: 13px; }
.metric svg { width: 100%; height: 7px; background: #edf2f8; border-radius: 4px; }
.bar-row { padding: 5px 0; border-top: 1px solid #e9eff5; }
.trend { display: block; width: 100%; height: auto; }
.notes { padding: 0; margin: 0; list-style: none; }
.notes li { margin-bottom: 8px; }
.muted { color: #6b7280; margin: 6px 0; }
.chip { display: inline-block; border-radius: 10px; font-size: 13px; font-weight: 650; padding: 2px 8px; margin-inline-end: 6px; background: #e5edf7; }
.good, .low { color: #12543c; background: #dcf4e8; }
.warn, .medium { color: #75420b; background: #fff0d0; }
.bad, .high { color: #8c231e; background: #fbe2df; }
.table-wrap { overflow-x: auto; background: white; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 7px; border-bottom: 1px solid #d6e0eb; }
thead { background: #e5edf7; }
@media (max-width: 650px) { .grid { grid-template-columns: 1fr; } }
@media print {
  body { background: white; font-size: 11pt; print-color-adjust: exact; }
  main { padding: 0; }
  section .card { margin-bottom: 8px; }
  .card, .bar-row, tr { break-inside: avoid; }
  h2, h3 { break-after: avoid; }
  .table-wrap { overflow: visible; }
  table { table-layout: fixed; font-size: 7pt; }
  th, td { padding: 3px; }
}
"""


def _e(value) -> str:
    return escape(str(value) if value is not None else "—")


def _num(value) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".") if value is not None else "—"


def _legend(labels, keys):
    return '<div class="legend">' + "".join(
        f'<span style="--color:{color}">{_e(labels[key])}</span>'
        for key, color in zip(keys, COLORS)
    ) + '</div>'


def _bars(rows, label_key, keys, labels, *, share=False, shared_scale=False):
    maxima = [max((row[key] for row in rows), default=0) or 1 for key in keys]
    if shared_scale:
        maxima = [max(maxima)] * len(keys)
    if share:
        maxima = [sum(row[keys[0]] for row in rows) or 1]
    blocks = []
    for row in rows:
        metrics = []
        for key, maximum, color in zip(keys, maxima, COLORS):
            value = row[key]
            ratio = value / maximum * 100
            shown = f"{value} · {ratio:.1f}%" if share else _num(value)
            metrics.append(f'<div class="metric" aria-label="{_e(labels[key])}">'
                           '<svg aria-hidden="true" viewBox="0 0 100 7" preserveAspectRatio="none">'
                           f'<rect width="{max(0, ratio):.2f}" height="7" fill="{color}"/></svg>'
                           f'<span>{_e(shown)}</span></div>')
        blocks.append(f'<div class="bar-row"><strong>{_e(row[label_key])}</strong>{"".join(metrics)}</div>')
    return ("" if share else _legend(labels, keys)) + "".join(blocks)


def _trend(daily, labels, keys, *, bars=False):
    left, width, bottom, height = 36, 514, 110, 90
    peak = max((day[key] for day in daily for key in keys), default=0)
    step = width / max(len(daily), 1)
    x = [left + step * (i + .5) for i in range(len(daily))]
    parts = ['<svg class="trend" viewBox="0 0 560 138" role="img">',
             f'<title>{_e(" / ".join(labels[key] for key in keys))}</title>']
    for fraction in (0, .5, 1):
        y = bottom - height * fraction
        parts.append(f'<path d="M{left} {y}h{width}" stroke="#d6e0eb"/>'
                     f'<text x="32" y="{y + 4}" font-size="11" text-anchor="end">{_e(_num(peak * fraction))}</text>')
    for key, color in zip(keys, COLORS[2:] if bars else COLORS):
        y = [bottom - height * day[key] / (peak or 1) for day in daily]
        if daily and not bars:
            points = " ".join(f"{px:.2f},{py:.2f}" for px, py in zip(x, y))
            parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>')
        for px, py, day in zip(x, y, daily):
            title = f'<title>{_e(day["date"])} · {_e(labels[key])}: {_e(_num(day[key]))}</title>'
            if bars:
                w = min(step * .75, 32)
                parts.append(f'<rect x="{px - w / 2:.2f}" y="{py:.2f}" width="{w:.2f}" '
                             f'height="{bottom - py:.2f}" fill="{color}">{title}</rect>')
            else:
                parts.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="2.4" fill="{color}">{title}</circle>')
    indexes = sorted({round(i * (len(daily) - 1) / 4) for i in range(5)}) if len(daily) >= 5 else range(len(daily))
    for i in indexes:
        px = max(left + 4, min(x[i], left + width - 13))
        parts.append(f'<text x="{px:.2f}" y="129" font-size="11" text-anchor="middle">{_e(daily[i]["date"][5:])}</text>')
    return "".join(parts) + "</svg>"


def _team_row(row):
    status = row["by_status"]
    counts = row["tasks_per_member"]
    return row | {
        "done": status["done"],
        "open": status["not_started"] + status["in_progress"],
        "handed_over": status["handed_over"],
        "discarded": status["discarded"],
        "tasks_per_member": " / ".join(_num(counts[k]) for k in ("min", "median", "max")) if counts else None,
        "members_present_but_no_tasks": ", ".join(row["members_present_but_no_tasks"]),
    }


def _table(rows, keys, labels, title):
    headers = "".join(f'<th scope="col">{_e(labels[key])}</th>' for key in keys)
    body = []
    for row in rows:
        cells = [_e(_num(value) if isinstance(value, (int, float)) else value) for value in (row.get(k) for k in keys)]
        body.append(f'<tr><th scope="row">{cells[0]}</th>' + "".join(f'<td>{c}</td>' for c in cells[1:]) + '</tr>')
    return (f'<h2>{_e(labels[title])}</h2><div class="table-wrap" tabindex="0" role="region" '
            f'aria-label="{_e(labels[title])}"><table><thead><tr>{headers}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


@dataclass(frozen=True)
class ReportContext:
    report: dict
    stats: dict
    labels: dict[str, str]

    def label(self, key: str) -> str:
        return _e(self.labels[key])

    def chip(self, key: str) -> str:
        return f'<span class="chip {_e(key)}">{self.label(key)}</span>'


def _kpi(ctx: ReportContext) -> str:
    daily = ctx.stats["daily"]
    teams = ctx.stats["teams"]
    tasks = ctx.stats["totals"]["tasks"]
    eligible = tasks - sum(row["by_status"]["discarded"] for row in teams)
    rate = f"{sum(row['by_status']['done'] for row in teams) / eligible:.1%}" if eligible else "—"
    metrics = (
        ("tasks", tasks), ("rate", rate),
        ("task_hours", _num(sum(row["task_hours"] for row in daily))),
        ("overtime_hours", _num(sum(row["overtime_hours"] for row in daily))),
        ("open_overdue", sum(row["open_overdue"] for row in teams)),
    )
    cards = "".join(f'<div class="card"><small>{ctx.label(key)}</small><strong>{_e(value)}</strong></div>'
                    for key, value in metrics)
    return f'<div class="grid kpis">{cards}</div><small>{ctx.label("hours_note")}</small>'


def _people_chart(ctx: ReportContext) -> str:
    people = ctx.stats["people"]
    top = sorted(people, key=lambda row: -row["tasks"])[:20]
    cutoff = ""
    if len(people) > 20:
        cutoff = f'<p><small>{_e(ctx.labels["people_note"].format(count=len(people)))}</small></p>'
    bars = _bars(top, "name", ("tasks", "task_hours"), ctx.labels)
    return f'<h2>{ctx.label("people_chart")}</h2><div class="card">{cutoff}{bars}</div>'


def _daily_chart(ctx: ReportContext) -> str:
    daily = ctx.stats["daily"]
    keys = ("tasks", "done")
    legend = _legend(ctx.labels, keys)
    tasks = _trend(daily, ctx.labels, keys)
    # 整段时间都没有加班：不画全是 0 的图，写一句「没有加班」
    overtime = (_trend(daily, ctx.labels, ("overtime_hours",), bars=True)
                if any(row["overtime_hours"] for row in daily) else f'<p class="muted">{ctx.label("no_overtime")}</p>')
    return (f'<h2>{ctx.label("daily")}</h2><div class="card">{legend}{tasks}'
            f'<h3>{ctx.label("overtime_hours")}</h3>{overtime}</div>')


def _team_chart(ctx: ReportContext) -> str:
    teams = [row | {"done": row["by_status"]["done"]} for row in ctx.stats["teams"]]
    bars = _bars(teams, "team", ("tasks", "done", "open_overdue"), ctx.labels, shared_scale=True)
    return f'<h2>{ctx.label("team_chart")}</h2><div class="card">{bars}</div>'


def _kind_chart(ctx: ReportContext) -> str:
    rows = [{"name": ctx.labels[key], "tasks": ctx.stats["kinds"][key]} for key in KINDS]
    bars = _bars(rows, "name", ("tasks",), ctx.labels, share=True)
    return f'<h2>{ctx.label("kinds")}</h2><div class="card">{bars}</div>'


def _notes(ctx: ReportContext, key: str, lines: list[str]) -> str:
    if not lines:
        return ""
    items = "".join(f'<li class="card">{line}</li>' for line in lines)
    return f'<h2>{ctx.label(key)}</h2><ul class="notes">{items}</ul>'


def _ai_points(ctx: ReportContext) -> str:
    summary = f'<h2>{ctx.label("summary")}</h2><div class="card">{_e(ctx.report["summary"])}</div>'
    points = [ctx.chip(item["level"]) + _e(item["text"]) for item in ctx.report["points"]]
    return summary + _notes(ctx, "points", points)


def _attention(ctx: ReportContext) -> str:
    lines = [ctx.chip(item["kind"]) + f'<strong>{_e(item["who"])}</strong><p>{_e(item["reason"])}</p>'
             for item in ctx.report["attention"]]
    return _notes(ctx, "attention", lines)


def _recommendations(ctx: ReportContext) -> str:
    items = sorted(ctx.report["recommendations"], key=lambda item: PRIORITIES.index(item["priority"]))
    return _notes(ctx, "recommendations", [ctx.chip(item["priority"]) + _e(item["text"]) for item in items])


def _limitations(ctx: ReportContext) -> str:
    return _notes(ctx, "limitations", [_e(text) for text in ctx.report["limitations"]])


def _people_table(ctx: ReportContext) -> str:
    return _table(ctx.stats["people"], PEOPLE_COLUMNS, ctx.labels, "people")


def _team_table(ctx: ReportContext) -> str:
    return _table([_team_row(row) for row in ctx.stats["teams"]], TEAM_COLUMNS, ctx.labels, "teams")


SECTIONS: dict[str, Callable[[ReportContext], str]] = {
    "kpi": _kpi,
    "daily_chart": _daily_chart,
    "people_chart": _people_chart,
    "team_chart": _team_chart,
    "kind_chart": _kind_chart,
    "ai_points": _ai_points,
    "attention": _attention,
    "recommendations": _recommendations,
    "limitations": _limitations,
    "people_table": _people_table,
    "team_table": _team_table,
}


def render_html(report: dict, stats: dict, lang: str, *, team_name: str | None = None,
                department_name: str | None = None, generated_at: str = "",
                sections: list[str] | None = None) -> str:
    """Render the selected sections in order inside the shared report document."""
    ctx = ReportContext(report, stats, LABELS[lang])
    period = stats["period"]
    scope = " · ".join(f"{ctx.labels[key]}: {name}" for key, name in (
        ("workshop", department_name), ("team", team_name or stats.get("scope_team"))) if name) or ctx.labels["plant"]

    blocks = []
    for key in SECTIONS if sections is None else sections:
        renderer = SECTIONS.get(key)
        if renderer is not None and (content := renderer(ctx)):
            blocks.append(f'<section data-section="{_e(key)}">{content}</section>')
    body = "\n".join(blocks)
    layout = ' class="default-sections"' if sections is None else ""
    return f"""<!doctype html>
<html lang="{_e('sr-Latn' if lang == 'sr' else lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{_e(CSP)}">
<title>{ctx.label('title')} · {_e(period['start'])} – {_e(period['end'])}</title>
<style>{CSS}</style>
</head>
<body><main>
<header>
<h1>{ctx.label('title')}</h1>
<p>{_e(period['start'])} – {_e(period['end'])} · {_e(scope)}</p>
<div>{ctx.label('generated')}: {_e(generated_at)} · {ctx.label('language')}</div>
</header>
<div{layout}>
{body}
</div>
<footer>{ctx.label('footer')}</footer>
</main></body></html>"""
