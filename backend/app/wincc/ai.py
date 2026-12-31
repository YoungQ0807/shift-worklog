"""报表末尾的 AI 总结。数字都由程序算，模型只写文字；定时报表里它失败了，报表照发。

发给外部模型的只有：代号（P1、P2…）、设备类型、量的种类、单位、统计数。类型、种类、单位都从固定
词表里选，认不出就写「设备」「数值」，所以位号、名称、报表名、来源、IP 不可能带出去（用户 2026-12-26）。
代号在本机换回名称。
"""

import json
import logging
import re

from sqlalchemy import func, select

from .. import ai_terms, analysis, llm_config
from ..models import WinccEvent, WinccPoint, WinccScreen
from ..translator import to_latin

log = logging.getLogger("wincc")

# 类型: (发出去的叫法 中 / 塞 / 英, 在名称、位号里认它的关键字)。先列的先认：「泵池」不能认成「泵」。
DEVICES = {
    "sagmill": ("半自磨机", "SAG mlin", "SAG mill", r"半自磨|\bsag\b|poluautogen"),
    "ballmill": ("球磨机", "kuglični mlin", "ball mill", r"球磨|磨机|kugli[cč]n|mlin|ball.?mill|\bmill\b"),
    "sump": ("泵池", "pumpni sanduk", "sump", r"泵池|pumpni sanduk|\bsump\b"),
    "pump": ("泵", "pumpa", "pump", r"泵|pump"),
    "cyclone": ("旋流器", "hidrociklon", "cyclone", r"旋流|ciklon|cyclone"),
    "flotation": ("浮选槽", "flotaciona ćelija", "flotation cell", r"浮选|flota"),
    "thickener": ("浓密机", "zgušnjivač", "thickener", r"浓密|浓缩|zgu[sš]nj|thicken"),
    "filterpress": ("压滤机", "filter presa", "filter press", r"压滤|过滤机|filter"),
    "vscreen": ("振动筛", "vibraciono sito", "vibrating screen", r"振动筛|筛|\bsito\b|screen"),
    "crusher": ("破碎机", "drobilica", "crusher", r"破碎|drobil|crush"),
    "conveyor": ("皮带", "transporter", "conveyor", r"皮带|输送|transporter|conveyor|\bbelt\b"),
    "compressor": ("空压机", "kompresor", "compressor", r"空压|压缩机|kompresor|compress"),
    "fan": ("风机", "ventilator", "fan", r"风机|ventilator|duvaljk|\bfan\b|blower"),
    "mixer": ("搅拌槽", "mešalica", "agitated tank", r"搅拌|me[sš]alic|mixer|agitat"),
    "bin": ("料仓", "bunker", "bin", r"料仓|矿仓|bunker|silos|\bbin\b"),
    "valve": ("阀门", "ventil", "valve", r"阀|\bventil\b|valve"),
    "motor": ("电机", "motor", "motor", r"电机|motor"),
    "tank": ("储罐", "rezervoar", "tank", r"罐|水池|rezervoar|\btank\b"),
}
QUANTITIES = {
    "fault": ("故障信号", "signal kvara", "fault signal", r"故障|kvar|fault|trip|alarm"),
    "current": ("电流", "struja", "current", r"电流|struj|current"),
    "power": ("功率", "snaga", "power", r"功率|snag|power"),
    "level": ("液位", "nivo", "level", r"液位|料位|nivo|level"),
    "flow": ("流量", "protok", "flow", r"流量|给矿|protok|flow|feed"),
    "pressure": ("压力", "pritisak", "pressure", r"压力|pritis|pressure"),
    "temperature": ("温度", "temperatura", "temperature", r"温度|测温|temp"),
    "density": ("浓度 / 密度", "gustina", "density", r"浓度|密度|gustin|densit"),
    "speed": ("转速 / 频率", "brzina / frekvencija", "speed / frequency", r"转速|频率|速度|brzin|frekven|speed|freq"),
    "vibration": ("振动", "vibracije", "vibration", r"振动(?!筛)|vibracije|vibration"),
}
OTHER = ("设备", "uređaj", "device")
VALUE = ("数值", "vrednost", "value")
RUNNING = ("运行信号", "signal rada", "running signal")
UNITS = {
    u.lower(): u
    for u in "A mA kA V kV W kW MW kWh MWh % m mm cm m³ m3 L t kg g m³/h m3/h L/min L/s t/h kg/h °C ℃ bar mbar "
    "Pa kPa MPa Hz rpm r/min m/s mm/s s min h pH g/L t/m³ t/m3 kg/m³ kg/m3".split()
}
LANGUAGE = {"zh": "简体中文", "sr": "塞尔维亚语，只用拉丁字母", "en": "英语"}
TITLE = {"zh": "AI 总结（仅供参考）", "sr": "AI rezime (samo informativno)", "en": "AI summary (for reference only)"}
FAILED = {
    "zh": "AI 总结这次没有生成，上面的数据不受影响。",
    "sr": "AI rezime ovog puta nije napravljen. Podaci iznad su ispravni.",
    "en": "The AI summary could not be generated this time. The data above is not affected.",
}
SYSTEM = """你为选矿厂的值班人员写一段运行总结。输入是 JSON：每个点有代号 code、设备类型 device、量的种类 quantity、本期统计 now、上一段同样长时间的统计 before、超限次数。
只返回 JSON：{"summary": "一两句总的情况", "items": ["…", "…"]}，items 最多 6 条，只写值得注意的：超限、和上一段相比变化明显、启停频繁、数据缺失多。没有就返回空数组。
要求：
- 提到某个点必须写成方括号代号，例如 [P1]，不要自己编代号或设备编号。
- 除方括号里的代号外，不要写任何阿拉伯数字：具体数值已经在报表里，用「升高」「明显减少」「多次」这样的说法。
- 原因只能写成「可能」，并给出现场可以检查什么。看不出原因就不写。received 是到达率，valid_rate 是有效数据率，均以应收数为分母。缺测或坏质量不能推断停机或故障。没有 before 不比较上期。
- null 表示没有数据，不是零。不要提出控制设备、修改参数的指令。
- 文字用"""


def _pick(table, text, default):
    return next((names for *names, pattern in table.values() if re.search(pattern, text)), default)


def describe(point, shape=None):
    """(设备类型, 量的种类, 单位)：只会是上面词表里的词"""
    # 位号里的下划线算分隔，否则 \\b 认不出 DEMO_MILL_RUN 里的 MILL
    text = " ".join((point.name_zh, point.name_sr, point.name_en, point.alias, point.item_id)).lower().replace("_", " ")
    device = _pick(DEVICES, text, DEVICES[shape][:3] if shape in DEVICES else OTHER)
    quantity = _pick(QUANTITIES, text, RUNNING if point.kind == "bool" else VALUE)
    return tuple(device), tuple(quantity), UNITS.get((point.unit or "").strip().lower(), "")


def _shapes(db):
    """画面上绑了这个点的图形：名称里认不出类型时用它"""
    found = {}
    for data in db.scalars(select(WinccScreen.data)):
        for item in data.get("items") or []:
            for pid in [*(item.get("bind") or {}).values(), *(v.get("point") for v in item.get("vars") or [])]:
                if type(pid) is int:
                    found.setdefault(pid, item.get("type"))
    return found


def _stats(row):
    keys = ("run_hours", "starts", "last") if row["kind"] == "bool" else ("avg", "min", "max", "last")
    out = {k: None if row[k] is None else float(f"{row[k]:.5g}") for k in keys}
    return out | {"received": round(row["arrival_rate"], 3), "valid_rate": round(row["valid_rate"], 3)}


def payload(db, report, body, before):
    """返回 (发给模型的内容, {代号: 本机名称})"""
    points = {p.id: p for p in db.scalars(select(WinccPoint).where(WinccPoint.id.in_(report.point_ids)))}
    shapes = _shapes(db)
    over = dict(
        db.execute(
            select(WinccEvent.point_id, func.count())
            .where(
                WinccEvent.at >= body["start"],
                WinccEvent.at < body["end"],
                WinccEvent.kind.in_(("hi", "lo")),
                WinccEvent.point_id.in_(list(points)),
            )
            .group_by(WinccEvent.point_id)
        ).all()
    )
    old = {r["point_id"]: r for r in before["rows"] if r["analysis_allowed"]}
    i = ("zh", "sr", "en").index(report.lang)
    items, names = [], {}
    for row in body["rows"]:
        if not row["analysis_allowed"]:
            continue
        n = len(items) + 1
        p = points[row["point_id"]]
        device, quantity, unit = describe(p, shapes.get(p.id))
        names[f"P{n}"] = row["name"]
        item = dict(code=f"P{n}", device=device[i], quantity=quantity[i], unit=unit, now=_stats(row))
        if p.id in old:
            item["before"] = _stats(old[p.id])
        if p.kind != "bool":
            item.update(low_limit=p.lo, high_limit=p.hi, times_over_limit=over.get(p.id, 0))
        items.append(item)
    return dict(period=report.kind, hours=round((body["end"] - body["start"]) / 3600000, 1), points=items), names


def _parse(names, lang):
    left, right = {"zh": "「」", "sr": "„”"}.get(lang, "“”")

    def sentence(text):
        """换回名称；写了数字或不存在的代号就不用这一句：报表里的数字只能来自程序"""
        if not isinstance(text, str) or not text.strip():
            return None
        rest = re.sub(r"\[(P\d+)\]", lambda m: "" if m[1] in names else m[0], text)
        if re.search(r"\d", rest):
            return None
        text = ai_terms.clean(text, lang)
        text = re.sub(r"\[(P\d+)\]", lambda m: f"{left}{names[m[1]]}{right}", to_latin(text) if lang == "sr" else text)
        return " ".join(text.split())[:600]

    def parse(content):
        got = json.loads(content)
        summary, items = sentence(got["summary"]), got.get("items") or []
        if not isinstance(items, list):
            raise ValueError("items")
        lines = [s for s in map(sentence, items[:6]) if s]
        if not summary and not lines:
            raise ValueError("empty")
        return dict(summary=summary or "", items=lines)

    return parse


def summarize(content, names, lang, attempts=2):
    """调模型。失败抛 analysis.AnalysisError。调用前先结束数据库事务：可能要等几分钟。"""
    messages = [
        dict(role="system", content=SYSTEM + LANGUAGE[lang] + "。" + ai_terms.rule(lang, "wincc")),
        dict(role="user", content=json.dumps(content, ensure_ascii=False)),
    ]
    return analysis.call_model(messages, feature="wincc_report", parse=_parse(names, lang), attempts=attempts)[0]


def lines(result, lang):
    return ["", TITLE[lang], *([result["summary"]] if result["summary"] else []), *("· " + s for s in result["items"])]


def scheduled(content, names, lang):
    """定时报表用：不抛异常，失败写一句说明。返回 (要附上的行, 是否成功)"""
    llm_config.invalidate()  # 接收服务是单独的进程，网页上改了 AI 设置它不知道，每次重读
    try:
        return lines(summarize(content, names, lang), lang), True
    except Exception as exc:  # noqa: BLE001  AI 出任何问题都不能耽误报表
        log.warning("WinCC 报表的 AI 总结没有生成（%s）", type(exc).__name__)
        return ["", FAILED[lang]], False
