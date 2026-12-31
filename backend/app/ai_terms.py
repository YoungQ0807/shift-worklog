"""模型提示与正文术语。只处理展示文字，不改统计数据、结构字段和引用。"""

import re

from .analysis_html import _TRANSLATIONS
from .equipment_parts import CATEGORIES, CATEGORY_LABEL, LANGS, RESULTS, RESULT_LABEL

_STATS = """tasks task_hours overtime_hours open_overdue scheduled_shifts present_shifts leave sick absent
cover_shifts_for_other_teams lead_tasks done open handed_over discarded hours_per_present_shift
handovers_out handovers_in max_handover_count avg_task_hours_done tasks_without_workers members
tasks_per_member members_present_but_no_tasks fault maintenance inspection other""".split()
_TERMS = {
    **{k: _TRANSLATIONS[k] for k in _STATS},
    **CATEGORIES, **RESULTS,
    "result": RESULT_LABEL, "fault_category": CATEGORY_LABEL,
    "not_started": ("未开始", "Nije započeto", "Not started"),
    "in_progress": ("进行中", "U toku", "In progress"),
    "status": ("状态", "Status", "Status"),
    "kind": ("类型", "Vrsta", "Type"),
    "team_group": ("班组单位", "Jedinica", "Team group"),
    "team_groups": ("班组单位", "Jedinice", "Team groups"),
    "by_status": ("按状态统计", "Po statusu", "By status"),
    "by_kind": ("按类型统计", "Po vrsti", "By type"),
    "sample_tasks": ("任务示例", "Primeri zadataka", "Sample tasks"),
    "scope_team": ("分析班组", "Izabrana ekipa", "Selected team"),
    "shift_hours": ("班次时长", "Trajanje smene", "Shift duration"),
    "daily_task_hours": ("每日任务工时", "Dnevni sati rada", "Daily task hours"),
    "tasks_without_times": ("时间不全的任务", "Zadaci bez vremena", "Tasks with missing times"),
    "with_hours": ("有工时的任务", "Zadaci sa satima rada", "Tasks with recorded hours"),
    "tasks_total": _TRANSLATIONS["tasks"],
    "as_lead": _TRANSLATIONS["lead_tasks"],
    "busy": ("正在工作", "Zauzet", "Busy"),
    "assigned": ("已安排", "Raspoređen", "Assigned"),
    "idle": ("暂未安排", "Slobodan", "Available"),
    "on_duty": ("在岗", "Na dužnosti", "On duty"),
    "candidates_on_duty": ("在岗候选人数", "Broj dostupnih kandidata", "Candidates on duty"),
    "shift_date": ("班次日期", "Datum smene", "Shift date"),
    "avg_hours": ("平均工时", "Prosečni sati rada", "Average hours"),
    "last_date": ("最近日期", "Poslednji datum", "Latest date"),
    "faults_by_part": ("各部件故障数", "Kvarovi po delu", "Faults by part"),
    "faults_last_30_days": ("近30天故障数", "Kvarovi u poslednjih 30 dana", "Faults in the last 30 days"),
    "received": ("到达率", "Stopa prijema", "Arrival rate"),
    "valid_rate": ("有效数据率", "Udeo važećih podataka", "Valid data rate"),
    "run_hours": ("运行时长", "Sati rada", "Running hours"),
    "times_over_limit": ("超限次数", "Broj prekoračenja", "Limit exceedances"),
    "low_limit": ("下限", "Donja granica", "Lower limit"),
    "high_limit": ("上限", "Gornja granica", "Upper limit"),
    "starts": ("启动次数", "Broj pokretanja", "Starts"),
    "before": ("上期", "Prethodni period", "Previous period"),
}
_STATUS = "not_started in_progress done handed_over discarded fault maintenance inspection other"
_GROUPS = {
    "analysis": _STATUS + " open_overdue tasks_without_workers members_present_but_no_tasks hours_per_present_shift "
                "cover_shifts_for_other_teams lead_tasks handovers_out handovers_in avg_task_hours_done with_hours",
    "assistant": _STATUS + " normal fixed pending on_duty busy assigned idle as_lead faults_by_part",
    "wincc": "received valid_rate run_hours starts before times_over_limit low_limit high_limit",
    "experience": " ".join((*RESULTS, *CATEGORIES)),
    "exam": "",
}


def rule(lang, feature="analysis"):
    i = LANGS.index(lang)
    terms = ", ".join(f"{k}={_TERMS[k][i]}" for k in _GROUPS[feature].split())
    return ("\nIn prose, never copy JSON keys, enum values or tool names. Use natural terms in the requested "
            "language. Preserve required JSON structure, equipment codes, models, PLC tags, [#123] and [P1]. " + terms)


# 只接受统计结构里的路径，排除文件名、网址和设备位号。
_TOKEN = re.compile(
    r"""(?:[a-zA-Z]{2,12}://|www\.)[^\s，。；）]+|(?<![a-zA-Z0-9_./\\@-])"""
    r"""(?P<quote>[`"'“‘]?)"""
    r"""(?:(?P<field>status|kind|result|fault_category)\s*=\s*|"""
    r"""(?P<path>(?:(?:stats|people|teams|daily|totals|rules|by_status|by_kind|kinds|now|before)(?:\[\d+\])?\.)+))?"""
    r"""(?P<key>[a-z][a-z_0-9]*)(?P<end>[`"'”’]?)"""
    r"""(?![a-zA-Z0-9_/\\@-]|\.[a-zA-Z0-9_])"""
)


def clean(text, lang):
    if not text:
        return text
    i = LANGS.index(lang)
    changed = set()

    def replace(match):
        key = match["key"]
        if key not in _TERMS:
            return match[0]
        if not (match["field"] or match["path"] or "_" in key
                or (lang != "en" and match["quote"] == match["end"] == "`")):
            return match[0]
        value = _TERMS[key][i]
        if key == "pending" and match["field"] != "result":
            value = ("待处理", "Na čekanju", "Pending")[i]
        changed.add(value)
        if match["field"]:
            value = _TERMS[match["field"]][i] + ("为" if lang == "zh" else ": ") + value
        if not match["quote"] or not match["end"]:
            return match["quote"] + value + match["end"]
        return value

    text = _TOKEN.sub(replace, text)
    if lang == "zh":
        for value in changed:
            text = re.sub(re.escape(value) + r"\s*[（(]\s*" + re.escape(value) + r"\s*[）)]", value, text)
    return text


def report(data, lang):
    out = dict(data)
    out["summary"] = clean(data["summary"], lang)
    for key, field in (("points", "text"), ("recommendations", "text"), ("attention", "reason")):
        if key in data:
            out[key] = [row | {field: clean(row[field], lang)} for row in data[key]]
    if "limitations" in data:
        out["limitations"] = [clean(s, lang) for s in data["limitations"]]
    return out


def answer(text, lang, tools):
    # 拓扑问答需要照抄台账中的列名和端口标识。
    if any("network" in t.get("name", "") for t in tools or []):
        return text
    return clean(text, lang)
