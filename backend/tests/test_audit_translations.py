"""检查审计调用里的固定文案，不执行前端代码。"""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT.parent / "frontend" / "src"
LANGS = ("zh", "sr", "en")


def literals(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        yield node.value
    elif isinstance(node, ast.IfExp):
        yield from literals(node.body)
        yield from literals(node.orelse)


def required():
    # 故障快照调用用 **target 传入固定对象名。
    keys = {"ent": {"fault_snapshot"}, "verb": set(), "field": set()}
    for path in (ROOT / "app").rglob("*.py"):
        for call in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
                continue
            if (call.func.attr not in ("log", "log_changes") or not isinstance(call.func.value, ast.Name)
                    or call.func.value.id != "audit"):
                continue
            args = {k.arg: k.value for k in call.keywords}
            for arg, group in (("entity", "ent"), ("action", "verb"), ("field", "field")):
                keys[group].update(literals(args.get(arg)))
            if call.func.attr == "log_changes":
                changes = call.args[2] if len(call.args) > 2 else args.get("changes")
                if changes:
                    for node in ast.walk(changes):
                        if isinstance(node, ast.Dict):
                            for key in node.keys:
                                keys["field"].update(literals(key))
                        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict":
                            keys["field"].update(k.arg for k in node.keywords if k.arg)
    return keys


def keys(body):
    return set(re.findall(r"""(?:^|,)\s*['"]?([\w.]+)['"]?\s*:(?!\s*['"]\s*['"])""", body))


def test_audit_translations():
    i18n = (SRC / "i18n.js").read_text(encoding="utf8")
    exam = (SRC / "examMessages.js").read_text(encoding="utf8")
    audit = (SRC / "auditMessages.js").read_text(encoding="utf8")
    missing = {}
    for group, needed in required().items():
        # 新字典每行是键、中文、塞语、英语，字符串中的逗号和转义由 literal_eval 处理。
        block = re.search(rf"const {group.upper()}\s*=\s*\[(.*?)^\]", audit, re.M | re.S)
        rows = ast.literal_eval("[" + re.sub(r"(?m)^\s*//.*$", "", block[1]) + "]") if block else []
        additions = re.findall(rf"Object.assign\(messages\[lang\].log\.{group}, \{{(.*)\}}\)", i18n)
        for i, lang in enumerate(LANGS):
            section = re.split(rf"(?m)^  {lang}: \{{", i18n)[1].split("\n  },")[0]
            log = section.split("\n    log: {")[1]
            have = keys(re.search(rf"(?m)^      {group}: \{{(.*)\}}", log)[1])
            if block:
                have.update(row[0] for row in rows if len(row) == 4 and row[i + 1].strip())
            else:
                # 也支持直接写成三语对象。
                obj = re.split(rf"\b{lang}:\s*\{{", audit)[1]
                have.update(keys(re.search(rf"\b{group}:\s*\{{([^}}]*)", obj)[1]))
            for body in additions:
                have.update(keys(body))
            if group == "verb":
                # 经验卡动作走 rcard.log，考试动作在文件末尾从 exam.verbs 合并。
                have.update(keys(re.search(r"rcard: .*?log: \{([^}]+)", section)[1]))
                have.update(keys(re.search(r"verbs: \{([^}]+)", exam.split(f"const {lang} =")[1])[1]))
            elif group == "field":
                # 拓扑列名和经验卡四栏走各自的字典。
                have.update(keys(re.search(r"topo: .*?cf: \{([^}]+)", section)[1]))
                have.update({"card_status", "phenomenon", "cause", "action", "result"})
            if diff := needed - have:
                missing[lang, group] = sorted(diff)
    assert not missing, missing
