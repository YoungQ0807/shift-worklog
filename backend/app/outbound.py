"""发给外部 AI 之前的脱敏（用户 2026-12-31）。

三个发送出口（translator._ask、analysis.call_model、assistant._post）都在这里过一遍：人名、工号、邮箱、
电话、证件号、IP、MAC 换成代号，回答回来在内网换回去。对话的每一轮（含查询结果和历史）都重新过一遍。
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
_PATTERNS = (
    ("MAIL", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    ("MAC", r"(?<![\w:-])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![\w:-])"),
    ("IP", r"(?<![\d.])(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){2,3}(?![\d]|\.\d)"),
    ("ID", r"(?<!\d)(?:\d{17}[\dXx]|\d{13})(?!\d)"),
    ("TEL", r"(?<![\w+])(?:\+\d{1,3}[ /-]?(?:\d[ /-]?){6,11}\d|1[3-9]\d{9}|06\d[ /-]?\d{3}[ -]?\d{3,4})(?!\d)"),
)


def is_local(base_url: str) -> bool:
    """AI 接口在内网 / 本机：数据不出公司。只看地址本身，不做域名解析。"""
    host = (urlparse(base_url).hostname or "").lower().rstrip(".")
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return bool(host) and (host == "localhost" or "." not in host or host.endswith((".local", ".lan", ".internal")))


def _people() -> tuple[list[str], list[str]]:
    from .db import SessionLocal
    from .models import User, Worker

    with SessionLocal() as db:
        names = set(db.scalars(select(Worker.name))) | set(db.scalars(select(User.full_name).where(User.role != "admin")))
        numbers = set(db.scalars(select(Worker.employee_no).where(Worker.employee_no.is_not(None))))
    return [n.strip() for n in names if n and len(n.strip()) >= 2], [n.strip() for n in numbers if n and len(n.strip()) >= 3]


class Redactor:
    """一次请求用一个：同样的内容按同样的顺序得到同样的代号。"""

    def __init__(self, names: list[str], numbers: list[str]):
        self.real: dict[str, str] = {}  # 代号 → 原文
        self._code: dict[str, str] = {}
        self._alias: dict[str, str] = {}  # 名字的拼音写法 → 原名
        for name in names:
            self._alias[name] = name
            latin = pseudonym.pinyin_name(name)
            if latin != name:
                family, _, given = latin.partition(" ")
                for other in (latin, f"{given} {family}".strip()):
                    if len(other) >= 5:
                        self._alias.setdefault(other, name)
        groups = [(k, p) for k, p in _PATTERNS]
        if self._alias:
            alts = [re.escape(n) if pseudonym._CJK.search(n) else r"(?<!\w)" + re.escape(n) + r"(?!\w)"
                    for n in sorted(self._alias, key=len, reverse=True)]
            groups.append(("NAME", "|".join(alts)))
        if numbers:
            groups.append(("NO", r"(?<![\w.-])(?:" + "|".join(map(re.escape, sorted(numbers, key=len, reverse=True)))
                           + r")(?![\w.-])"))
        self._re = re.compile("|".join(f"(?P<{k}>{p})" for k, p in groups))

    def _replace(self, m: re.Match) -> str:
        kind, value = m.lastgroup, m.group(0)
        if kind == "NAME":
            value = self._alias[value]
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

        return re.sub(r"(?:NAME|NO|MAIL|TEL|ID|IP|MAC)_X\d{2,}", back, s)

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


QA_KEY = "ai_external_qa"  # 系统设置「允许 AI 问答发给外部服务」，默认关


def external_qa_allowed(db) -> bool:
    from .models import AppSetting

    row = db.get(AppSetting, QA_KEY)
    return row is not None and row.value is True


def redactor(base_url: str) -> Redactor | None:
    return None if is_local(base_url) else Redactor(*_people())
