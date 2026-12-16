"""Comparison keys only. Never change the source model or infer an order from a series."""
import re

BLANK_VALUES = ("", "-", "—", "n/a", "未知", "待确认", "未填写")


def is_blank(value):
    return str(value or "").strip().casefold() in BLANK_VALUES


# Fold full-width ASCII, not superscripts, fractions or other engineering symbols.
_WIDTH = {i: i - 0xFEE0 for i in range(0xFF01, 0xFF5F)}
_WIDTH.update(str.maketrans("‐‑‒–—−", "------"))


def key(value):
    return " ".join(str(value or "").translate(_WIDTH).casefold().split())


def compact(value):
    text = key(value)
    return "" if is_blank(text) or text == "/" else text.replace(" ", "")


# Only exact, known spellings. Never strip arbitrary company names or match substrings.
_ALIASES = {
    "siemens": ("西门子", "西门子 Siemens", "Siemens 西门子"),
    "meanwell": ("明纬", "明纬 MEAN WELL"),
    "phoenixcontact": ("菲尼克斯电气", "菲尼克斯电气 PHOENIX CONTACT"),
    "weidmüller": ("魏德米勒", "Weidmuller", "魏德米勒 Weidmüller"),
    "schneiderelectric": ("施耐德", "施耐德电气", "施耐德 Schneider Electric"),
    "inovance": ("汇川技术", "汇川技术 Inovance"),
    "tp-link": ("普联", "普联 TP-LINK"),
    "mcgs": ("昆仑通态", "昆仑技创", "昆仑通态 / 昆仑技创 MCGS", "昆仑技创 MCGS（昆仑通态）"),
    "moxa": ("摩莎", "摩莎 Moxa"),
    "3onedata": ("三旺通信", "三旺通信 3onedata"),
}
_MAKERS = {compact(alias): brand for brand, aliases in _ALIASES.items() for alias in (brand, *aliases)}

# Only a complete code, including its variant suffix. Do not correct O/0 or I/1.
_TAIL = r"[0-9][a-z]{2}[0-9]{2}-[0-9][a-z]{2}[0-9]"
_SIEMENS = re.compile(
    rf"(?:6es7|6gk[57]|6av[26])[0-9]{{3}}-{_TAIL}|"
    r"6ep[0-9]{4}-[0-9][a-z]{2}[0-9]{2}(?:-[0-9][a-z]{2}[0-9])?"
)
_SHORT = re.compile(rf"[0-9]{{3}}-{_TAIL}")


def maker(value):
    token = compact(value)
    return _MAKERS.get(token, token)


def infer(model, manufacturer):
    token = compact(model)
    if _SIEMENS.fullmatch(token) and maker(manufacturer) in ("", "siemens"):
        return token.upper()
    return ""


def model_key(value):
    token = compact(value)
    if not token or _SIEMENS.fullmatch(token):
        return token
    return key(value)


def candidate_keys(model, order):
    """Include legacy abbreviated models for review only, never as proof of equality."""
    keys = {compact(model), compact(order)} - {""}
    for token in list(keys):
        if _SHORT.fullmatch(token):
            keys.add("6es7" + token)
        elif token.startswith("6es7") and _SHORT.fullmatch(token[4:]):
            keys.add(token[4:])
    return keys


def conflicting_order(model, manufacturer, order):
    number = compact(order)
    detected = infer(model, manufacturer)
    return bool(detected and number and detected.lower() != number)


def effective_order(model, manufacturer, order):
    return compact(order) or infer(model, manufacturer).lower()


def same_order(model, order, other_model, other_order):
    """One declared number may be stored in the opposite model column."""
    if order and other_order:
        return order == other_order
    return bool((order and order == compact(other_model)) or
                (other_order and other_order == compact(model)))
