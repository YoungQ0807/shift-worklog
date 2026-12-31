"""发给外部 AI 之前的脱敏（用户 2026-12-31）。

三个发送出口（translator._ask、analysis.call_model、assistant._post）都在这里过一遍：人名、工号、邮箱、
电话、证件号、IP、MAC、设备位号、网络设备名换成代号，回答回来在内网换回去。对话的每一轮（含查询结果和历史）都重新过一遍。
代号对照只在内存里。设备名称、故障描述这类正文照常发送；图纸翻译和扫描件识别按用户要求不变。
发给本地模型（内网地址）时不处理。
"""

import ipaddress
import json
import re
from urllib.parse import urlparse

from sqlalchemy import select

from . import pseudonym

NOTE = "\n\nCodes such as NAME_X01 or IP_X01 are privacy placeholders. Copy each one exactly; never translate or alter it."
# 前后界限只看拉丁字母和数字：紧挨着中文（“电话138…”“Petar在修”）也要认出来
_W = "A-Za-z0-9_À-ž"
_PATTERNS = (
    ("MAIL", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    ("MAC", r"(?<![A-Za-z0-9_-])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![A-Za-z0-9_-])"),
    # IPv6 只挑出像的，_replace 里再用 ipaddress 核对（时间 10:30:00 不算）
    ("IPSIX", r"(?<![A-Za-z0-9_.])[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){2,7}(?:\.\d{1,3}){0,3}(?![A-Za-z0-9_])"),
    ("IP", r"(?<![\d.])(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){2,3}(?![\d]|\.\d)"),
    ("ID", r"(?<!\d)(?:\d{17}[\dXx]|\d{13})(?!\d)"),
    ("TEL", r"(?<![A-Za-z0-9_+])(?:\+\d{1,3}[ /-]?(?:\d[ /-]?){6,11}\d|1[3-9]\d{9}|06\d[ /-]?\d{3}[ -]?\d{3,4})(?!\d)"),
)
# 通用的账号 / 名称，不是个人信息
_GENERIC = {"admin", "administrator", "管理员", "系统管理员"}
# 一两位的工号只在写明是工号时换（到处换会弄乱设备号和数量）
_LABELS = tuple(label + sep for label in ("工号", "employee_no", 'employee_no"', "employee no", "employee number", "radni broj")
                for sep in ("", " ", ":", ": ", "：", ' "', ': "', "="))


def is_local(base_url: str) -> bool:
    """AI 接口在内网 / 本机：数据不出公司。只认直接写的内网 IP 和 localhost：
    域名解析结果会变（查的时候在内网、连的时候在外网），一律按外网处理。"""
    host = (urlparse(base_url).hostname or "").lower()
    ip = _ip(host)
    return host == "localhost" or bool(ip and (ip.is_private or ip.is_loopback or ip.is_link_local))


# 一个字符的设备名、一两位的纯数字位号：到处换会弄乱正文和数量，只在写明是设备的地方换
_THING_LABELS = tuple(label + sep for label in ("位号", "设备编号", "设备名", "code", "equipment", "device", "from", "to")
                      for sep in ("", " ", ":", ": ", "：", ' "', ': "', '": ', '": "', "="))


def _short(t: str) -> bool:
    return len(t) < 2 or (t.isdigit() and len(t) < 3)


def tag(code: str) -> str:
    """给模型看的位号：很短的标明“位号”，拼在一行里也认得出、换得掉。"""
    return f"位号 {code}" if _short(code.strip()) else code


def _things(translating: bool) -> list[str]:
    """设备位号和网络设备名。问答和分析全部换；翻译时网络设备名只换像编号的（带字母或数字），
    “核心交换机”这类普通词换掉就译不出来了。一两位的纯数字不换（会弄乱数量）。"""
    from .db import SessionLocal
    from .models import Equipment, TopologyLedger

    with SessionLocal() as db:
        codes = set(db.scalars(select(Equipment.code)))
        devices = set()
        for data in db.scalars(select(TopologyLedger.data)):
            devices |= {str(d.get("设备名") or "") for d in (data or {}).get("devices") or [] if isinstance(d, dict)}
    if translating:
        devices = {d for d in devices if re.search("[A-Za-z0-9]", d)}
    return [t for t in {x.strip() for x in codes | devices} if t]


def _ip(text: str):
    try:
        return ipaddress.ip_address(text)
    except ValueError:
        return None


def _people() -> tuple[list[str], list[str]]:
    """员工姓名、所有账号的姓名和登录名（含管理员）、工号。"""
    from .db import SessionLocal
    from .models import User, Worker

    with SessionLocal() as db:
        names = set(db.scalars(select(Worker.name))) | set(db.scalars(select(User.full_name)))
        names |= set(db.scalars(select(User.username)))
        numbers = set(db.scalars(select(Worker.employee_no).where(Worker.employee_no.is_not(None))))
    return ([n.strip() for n in names if n and len(n.strip()) >= 2 and n.strip().casefold() not in _GENERIC],
            [n.strip() for n in numbers if n and n.strip()])


class Redactor:
    """一次请求用一个：同样的内容按同样的顺序得到同样的代号。"""

    def __init__(self, names: list[str], numbers: list[str], things: list[str] = ()):
        self.real: dict[str, str] = {}  # 代号 → 原文
        self._code: dict[str, str] = {}
        self._alias: dict[str, str] = {}  # 名字的拼音写法 → 原名
        written = set()
        for name in names:
            written.add(name)
            self._alias[name.casefold()] = name
            latin = pseudonym.pinyin_name(name)
            if latin != name:
                family, _, given = latin.partition(" ")
                for other in (latin, f"{given} {family}".strip()):
                    if len(other) >= 5:
                        written.add(other)
                        self._alias.setdefault(other.casefold(), name)
        groups = list(_PATTERNS)
        if written:
            # 很短的名字按原样大小写认（不然会换掉正文里的普通单词）；其余不分大小写
            alts = [re.escape(n) if pseudonym._CJK.search(n)
                    else f"(?<![{_W}])" + (f"(?i:{re.escape(n)})" if len(n) >= 4 else re.escape(n)) + f"(?![{_W}])"
                    for n in sorted(written, key=len, reverse=True)]
            groups.append(("NAME", "|".join(alts)))
        if numbers:
            numbers = sorted(numbers, key=len, reverse=True)
            end = r"(?![A-Za-z0-9_-]|\.\d)"
            alts = [r"(?<![A-Za-z0-9_.-])" + re.escape(n) + end for n in numbers if len(n) >= 3]
            alts += [f"(?<={re.escape(label)})" + re.escape(n) + end for n in numbers if len(n) < 3 for label in _LABELS]
            groups.append(("NO", "|".join(alts)))
        if things:  # 中文开头 / 结尾的设备名紧挨着中文也要认；编号不能只认出半截
            things = sorted(things, key=len, reverse=True)
            alts = [(f"(?<![{_W}])" if re.match(f"[{_W}]", t) else "") + f"(?i:{re.escape(t)})"
                    + (f"(?![{_W}]|-[0-9A-Za-z])" if re.search(f"[{_W}]$", t) else "") for t in things if not _short(t)]
            alts += [f"(?<={re.escape(label)})(?i:{re.escape(t)})(?![A-Za-z0-9_-]|\\.\\d)"
                     for t in things if _short(t) for label in _THING_LABELS]
            groups.append(("TAG", "|".join(alts)))
        self._re = re.compile("|".join(f"(?P<{k}>{p})" for k, p in groups))

    def _replace(self, m: re.Match) -> str:
        kind, value = m.lastgroup, m.group(0)
        if kind == "NAME":
            value = self._alias.get(value.casefold(), value)
        elif kind == "IPSIX":
            if len(value.rstrip(":")) < 3 or not _ip(value):
                return value
            kind = "IP"
        code = self._code.get(value)
        if code is None:
            code = self._code[value] = f"{kind}_X{sum(c.startswith(kind + '_') for c in self.real) + 1:02d}"
            self.real[code] = value
        return code

    def mask(self, text: str) -> str:
        return self._re.sub(self._replace, text)

    def body(self, body: dict) -> dict:
        """请求内容脱敏后的副本。"""
        messages = []
        for message in body.get("messages", []):
            m = dict(message)
            for key in ("content", "reasoning_content"):
                if isinstance(m.get(key), str):
                    m[key] = self.mask(m[key])
            if m.get("tool_calls"):
                m["tool_calls"] = [c | {"function": c["function"] | {"arguments": self.mask(c["function"].get("arguments") or "")}}
                                   if isinstance(c.get("function"), dict) else c for c in m["tool_calls"]]
            messages.append(m)
        if self.real and messages and messages[0].get("role") == "system":
            messages[0]["content"] += NOTE
        return body | {"messages": messages}

    def _text(self, s: str, latin: bool) -> str:
        def back(m):
            value = self.real.get(m.group(0))
            if value is None:
                return m.group(0)
            return pseudonym.pinyin_name(value) if latin and m.group(0).startswith("NAME_") else value

        return re.sub(r"(?:NAME|NO|TAG|MAIL|TEL|ID|IP|MAC)_X\d{2,}", back, s)

    def _walk(self, value, latin: bool = False):
        if isinstance(value, str):
            return self._text(value, latin)
        if isinstance(value, list):
            return [self._walk(v, latin) for v in value]
        if isinstance(value, dict):  # 塞语 / 英语栏里的中文名写拼音
            return {k: self._walk(v, latin or k in ("sr", "en")) for k, v in value.items()}
        return value

    def restore(self, s: str) -> str:
        if not self.real or "_X" not in s:
            return s
        try:
            data = json.loads(s)
        except ValueError:
            return self._text(s, False)
        return json.dumps(self._walk(data), ensure_ascii=False)

    def answer(self, reply: dict) -> dict:
        """回答里的代号换回原文（正文和要查询的参数）。"""
        for choice in reply.get("choices") or []:
            m = choice.get("message") if isinstance(choice, dict) else None
            if not isinstance(m, dict):
                continue
            for key in ("content", "reasoning_content"):
                if isinstance(m.get(key), str):
                    m[key] = self.restore(m[key])
            for call in m.get("tool_calls") or []:
                f = call.get("function") if isinstance(call, dict) else None
                if isinstance(f, dict) and isinstance(f.get("arguments"), str):
                    f["arguments"] = self.restore(f["arguments"])
        return reply


QA_KEY = "ai_external_qa"  # 系统设置「AI 问答发给外部服务（脱敏后）」，默认开（用户 2026-12-31：AI 不能停用）


def external_qa_allowed(db) -> bool:
    from .models import AppSetting

    row = db.get(AppSetting, QA_KEY)
    return row is None or row.value is True


def redactor(base_url: str, *, translating: bool = False) -> Redactor | None:
    return None if is_local(base_url) else Redactor(*_people(), _things(translating))
