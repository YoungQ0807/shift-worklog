"""Keep the frontend's translated API errors in sync with backend source."""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Use {n} for numeric substitutions and {x} for other substitutions.
ALLOW_RAW = {
    "account locked for {n} min",  # Login.vue localizes HTTP 423 and extracts the duration.
    "address: {x}",  # Server address settings retain operating-system diagnostics.
    "api_key required",  # AI connection settings only.
    "api_key required when changing the API host",  # AI connection settings only.
    "app not downloaded yet; run update.ps1 -Online on the server",  # Bootstrap response before the frontend is installed.
    "backup: {x}",  # Storage settings retain backup diagnostics.
    "bad hours: {x}",  # Schedule settings retain the hours parser's diagnostic.
    "bad shift_kind",  # Attendance UI supplies valid shift kinds.
    "bad status",  # Attendance UI supplies valid status values.
    "cannot reach API: {x}",  # AI connection settings retain upstream diagnostics.
    "client_id already used",  # Internal offline-sync identifier conflict.
    "edit the original text via PATCH /tasks/{id}",  # API-only guidance for editing the source language.
    "HTTP {n}: {x}",  # AI connection settings retain the upstream response.
    "invalid token",  # The API client handles HTTP 401 by returning to login.
    "month required (YYYY-MM)",  # Attendance UI supplies a formatted month.
    "nothing to translate",  # Translation API guard for records without source text.
    "password change required",  # The API client redirects to the password change page.
    "restore: {x}",  # Storage settings retain restore diagnostics.
    "role not found",  # Roster account UI supplies a role from the loaded list.
    "unexpected /models response",  # AI connection settings diagnose an upstream endpoint.
    "unknown column {x}",  # The roster UI supplies column keys from the loaded schema.
    "update: {x}",  # System update settings retain update diagnostics.
    "use team login",  # Login.vue switches to team login and shows localized guidance.
    "{name}: {chk['error']}",  # Storage settings pass through path-check diagnostics.
}

# Rules whose messages are assembled outside the raising call.
RULES_DYNAMIC = {
    "asst_cfg": "backend/app/assistant.py:466",
    "asst_time": "backend/app/assistant.py (_remaining)",
    "file_type": "backend/app/knowledge.py:116",
    "addr_bad": "backend/app/server_address.py:40",
    "addr_empty": "backend/app/server_address.py:34",
    "addr_win": "backend/app/server_address.py:96",
    "addr_task": "backend/app/server_address.py:102",
    "other_dept": "backend/app/routers/workers.py:645 and backend/app/routers/equipment.py:569",
    "path_abs": "backend/app/storage_service.py:73",
    "path_upl": "backend/app/storage_service.py:77",
    "path_write": "backend/app/storage_service.py:85",
    "rs_404": "backend/app/restore_service.py:76",
    "rs_win": "backend/app/restore_service.py:78",
    "rs_task": "backend/app/restore_service.py:88",
    "rs_busy": "backend/app/restore_service.py:80",
    "upd_net": "backend/app/update_service.py (check / request)",
    "upd_token": "backend/app/update_service.py (_get)",
    "upd_access": "backend/app/update_service.py (_latest)",
    "upd_fine": "backend/app/update_service.py (save_token)",
    "upd_new": "backend/app/update_service.py (request)",
    "upd_win": "backend/app/update_service.py (request)",
    "upd_task": "backend/app/update_service.py (request)",
    "win_only": "backend/app/storage_service.py:138",
    "no_task": "backend/app/storage_service.py:141",
    "no_tasks": "backend/app/analysis.py (AnalysisError, shown as the report's error)",
    "arch_unset": "backend/app/storage_service.py:180",
    "eq_dup": "backend/app/routers/equipment.py:564",
    "analysis_json": "backend/app/analysis.py:351",
}

JS_STRING = r"""(?:'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*")"""
JS_RULE = re.compile(
    rf"\[/(?P<pattern>(?:\\.|[^/\\])*)/(?P<flags>[a-z]*),\s*"
    rf"(?P<key>{JS_STRING})(?:,\s*{JS_STRING})*\],"
)
JS_ENTRY = re.compile(r"(\w+):\s*(\[.*\]),")
NUMERIC_NAME = re.compile(r"(?:^|_)(?:n|id|mins|count|days|hours|periods|code)$", re.I)


def detail_argument(call):
    """Find the detail argument for the supported call signatures."""
    name = call.func
    if (
        isinstance(name, ast.Name) and name.id == "HTTPException"
        or isinstance(name, ast.Attribute) and name.attr == "HTTPException"
    ):
        keywords = ("detail",)
    elif isinstance(name, ast.Name) and name.id == "require":
        # task_service.require(db, task, user, key) has no detail argument.
        if len(call.args) >= 3 or any(kw.arg in {"db", "task", "user", "key"} for kw in call.keywords):
            return None
        keywords = ("msg", "detail")
    elif (
        isinstance(name, ast.Attribute)
        and name.attr == "require"
        and isinstance(name.value, ast.Name)
        and name.value.id == "permissions"
    ):
        keywords = ("msg", "detail")
    else:
        return None
    for kw in call.keywords:
        if kw.arg in keywords:
            return kw.value
    return call.args[1] if len(call.args) > 1 else None


def detail_parts(node):
    """Return the raw whitelist template and two representative renderings."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return (node.value,) * 3
    if isinstance(node, ast.FormattedValue):
        name = ast.unparse(node.value).split(".")[-1]
        numeric = node.format_spec is not None or NUMERIC_NAME.search(name)
        template = "{n}" if numeric else "{x}"
        sample = "3" if numeric else "X"
        if node.conversion in (ord("r"), ord("a")):
            return template, repr(sample), repr("3")
        return template, sample, "3"
    if isinstance(node, ast.JoinedStr):
        template, sample, numeric_sample = (
            "".join(parts) for parts in zip(*(detail_parts(part) for part in node.values))
        )
        # Keep the generic settings passthrough specific to its source expressions.
        if template == "{x}: {x}":
            template = ast.unparse(node)[2:-1].replace('"', "'")
        return template, sample, numeric_sample
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        # Keep literal prefixes/suffixes even when their payload is computed.
        left, right = detail_parts(node.left), detail_parts(node.right)
        if left or right:
            return tuple(a + b for a, b in zip(left or ("{x}", "X", "3"), right or ("{x}", "X", "3")))
    return None


def backend_details():
    for path in sorted((ROOT / "backend/app").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
            if isinstance(node, ast.Call):
                parts = detail_parts(detail_argument(node))
                if parts:
                    yield parts, f"{path.relative_to(ROOT)}:{node.lineno}"


def frontend_translations():
    source = (ROOT / "frontend/src/apiErrors.js").read_text(encoding="utf-8")
    translations = re.search(r"^const T = \{\n(.*?)^\}", source, re.M | re.S)[1]
    rule_source = re.search(r"^const RULES = \[\n(.*?)^\]", source, re.M | re.S)[1]
    entries = {}
    for line in translations.splitlines():
        match = JS_ENTRY.fullmatch(line.strip())
        assert match, f"Unrecognized translation entry: {line}"
        key, values = match.groups()
        assert key not in entries, f"Duplicate translation key: {key}"
        entries[key] = ast.literal_eval(values)

    rules = []
    for line in rule_source.splitlines():
        match = JS_RULE.fullmatch(line.strip())
        assert match, f"Unrecognized translation rule: {line}"
        pattern, flags, key = match.groups()
        # These are the JS matching flags supported by the translation table.
        assert set(flags) <= set("imsu"), f"Unsupported JS regex flags: {flags}"
        python_flags = re.NOFLAG
        for flag, value in (("i", re.I), ("m", re.M), ("s", re.S)):
            if flag in flags:
                python_flags |= value
        rules.append((ast.literal_eval(key), re.compile(pattern.replace(r"\/", "/"), python_flags)))
    return entries, rules


def test_api_error_translations():
    entries, rules = frontend_translations()
    assert {key for key, _ in rules} <= entries.keys()
    for key, values in entries.items():
        assert isinstance(values, list) and len(values) == 3 and all(
            isinstance(value, str) and value.strip() for value in values
        ), f"{key} must have three non-empty translations"

    missing = set()
    matched_rules = set()
    for (template, *samples), location in backend_details():
        matches = {
            index for index, (_, rule) in enumerate(rules)
            if any(rule.search(sample) for sample in samples)
        }
        matched_rules.update(matches)
        if not matches and template not in ALLOW_RAW:
            missing.add(f"{location}: {template}")

    stale = [
        f"{key}: /{rule.pattern}/"
        for index, (key, rule) in enumerate(rules)
        if index not in matched_rules and key not in RULES_DYNAMIC
    ]
    problems = [
        *(f"Untranslated: {item}" for item in sorted(missing)),
        *(f"Unmatched rule: {item}" for item in stale),
    ]
    assert not problems, "\n" + "\n".join(problems)
