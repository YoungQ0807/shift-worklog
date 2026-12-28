"""监控视频拓扑图的数据规则（纯函数，不碰数据库）：页面字段 ↔ 系统字段、检查、两版差别、缺哪些译文。

页面程序（frontend/public/camera-app/app.js）用自己的短字段名；存库时换成系统统一的 name_zh / name_sr / name_en，
读出时换回来，两边互换不丢信息（test_camera_topology.py 会查）。
"""

import re
from collections import Counter

MAX_NODES = 20000
# 页面字段 → 存库字段。没列出的字段（ip、srv、chNo、camType、xlHold、areaSlot……）原样保存
FIELDS = {
    "name": "name_zh", "en": "name_en", "sr": "name_sr",
    "area": "area_zh", "areaEn": "area_en", "areaSr": "area_sr",
    "photoRefs": "photo_refs", "locationText": "location", "noteText": "note",
}
_BACK = {v: k for k, v in FIELDS.items()}
_IP = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")
PHOTO_ID = re.compile(r"^(?:D\d{1,8}|p-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})$", re.I)


def to_db(nodes: list[dict]) -> list[dict]:
    return [{FIELDS.get(k, k): v for k, v in n.items()} for n in nodes]


def to_page(nodes: list[dict]) -> list[dict]:
    return [{_BACK.get(k, k): v for k, v in n.items()} for n in nodes]


def valid(nodes) -> bool:
    """页面字段的节点表能不能存：和 app.js 的 validate() 一致（编号唯一、上级存在、不成环、IP 格式对）。"""
    if not isinstance(nodes, list) or len(nodes) > MAX_NODES:
        return False
    parents: dict[str, str | None] = {}
    for n in nodes:
        if not isinstance(n, dict) or any(k in n for k in _BACK):
            return False
        nid, ip, refs = n.get("id"), n.get("ip"), n.get("photoRefs", [])
        if not isinstance(nid, str) or not nid or nid in parents:
            return False
        if not isinstance(n.get("name"), str) or not n["name"].strip() or not isinstance(n.get("en"), str):
            return False
        if not isinstance(ip, str) or (ip and not (_IP.match(ip) and all(int(x) <= 255 for x in ip.split(".")))):
            return False
        if not isinstance(refs, list) or any(not isinstance(r, str) or not PHOTO_ID.match(r) for r in refs) or len(set(refs)) != len(refs):
            return False
        if "parent" not in n or not (n["parent"] is None or isinstance(n["parent"], str)):
            return False
        parents[nid] = n["parent"]
    done: set[str] = set()
    for nid in parents:
        chain: set[str] = set()
        while nid is not None and nid not in done:
            if nid in chain or nid not in parents:
                return False
            chain.add(nid)
            nid = parents[nid]
        done |= chain
    return True


def photo_ids(nodes: list[dict]) -> set[str]:
    """存库字段的节点用到的照片。"""
    return {r for n in nodes for r in n.get("photo_refs") or []}


def title(n: dict) -> str:
    """操作记录里怎么叫这个节点。"""
    return " ".join(x for x in (n.get("code"), n.get("ip"), n.get("name_zh")) if x) or n["id"]


def _plain(v):
    if isinstance(v, dict) and "values" in v:  # 位置 / 备注：{values: [中, 英, 塞], review}
        return " / ".join(x for x in v["values"] if x)
    if isinstance(v, (dict, list)):
        return ", ".join(map(str, v))
    return v


def diff(old: list[dict] | None, new: list[dict]) -> tuple[list[dict], dict]:
    """两版（存库字段）差在哪：([{action, name, field, old, new}], {added, changed, removed})。"""
    a, b = {n["id"]: n for n in old or []}, {n["id"]: n for n in new}
    where = {i: title(n) for i, n in (a | b).items()}
    out, count = [], Counter()
    skip = {"id", "below", "placementUnder", "nameReview", "areaReview", "sourceName"}  # 排版和校对标记，不值得留痕
    brief = lambda n: {k: (where.get(v, v) if k == "parent" else _plain(v)) for k, v in n.items() if k not in skip and v not in (None, "", [])}
    for i, n in b.items():
        if i not in a:
            count["added"] += 1
            out.append({"action": "create", "name": where[i], "new": brief(n)})
            continue
        fields = [k for k in dict.fromkeys([*a[i], *n]) if k not in skip and (a[i].get(k) or None) != (n.get(k) or None)]
        count["changed"] += bool(fields)
        for k in fields:
            show = (lambda v: where.get(v, v)) if k == "parent" else _plain
            out.append({"action": "update", "name": where[i], "field": k, "old": show(a[i].get(k)), "new": show(n.get(k))})
    for i, n in a.items():
        if i not in b:
            count["removed"] += 1
            out.append({"action": "delete", "name": title(n), "old": brief(n)})
    return out, {k: v for k, v in count.items() if v}


def missing_texts(nodes: list[dict]) -> dict[str, tuple[str, dict, bool]]:
    """{原文: (原文语言, {zh, sr, en} 已经填了的, 能否共用)}：设备、分组、区域、位置、备注里缺译文的（存库字段）。

    摄像头名称不翻：用表格里的完整原名，各种语言都一样显示（用户 2026-12-21）。
    """
    out: dict[str, tuple[str, dict, bool]] = {}

    def add(zh, sr, en, *, shared):
        have = {"zh": (zh or "").strip(), "sr": (sr or "").strip(), "en": (en or "").strip()}
        lang = next((l for l in ("zh", "en", "sr") if have[l]), None)
        if lang is None or all(have.values()) or len(have[lang]) > 500:
            return
        # 拓扑图按原文去重，同一段同时用作标签和备注时按备注处理。
        _, known, allowed = out.get(have[lang], (lang, {}, True))
        out[have[lang]] = (lang, {l: have[l] or known.get(l, "") for l in have}, shared and allowed)

    for n in nodes:
        if not n.get("ip") or n.get("code"):
            add(n.get("name_zh"), n.get("name_sr"), n.get("name_en"), shared=True)
        if n.get("area_zh"):
            add(n["area_zh"], n.get("area_sr"), n.get("area_en"), shared=True)
        for k in ("location", "note"):
            v = (n.get(k) or {}).get("values") or []
            if len(v) == 3:
                add(v[0], v[2], v[1], shared=k == "location")
    return {s: x for s, x in out.items() if not all(x[1].values())}
