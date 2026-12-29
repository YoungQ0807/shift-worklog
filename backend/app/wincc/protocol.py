"""MICA UDP V4。只处理字节，不访问数据库、时钟和网络。

外层 32 字节明文（标识、来源、salt、计数器）+ AES-256-GCM 密文（40 字节内层包头和内容）+ 16 字节校验。
"""

import json
import math
import os
import re
import struct
import zlib
from collections import OrderedDict
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

DATA, TABLE, HEARTBEAT, ALARM, ALARM_STATUS = 1, 2, 3, 4, 5
ALARM_ID = re.compile("[0-9a-f]{16}")
ALARM_NAMES = ("src", "cond", "cls", "typ", "area")
MAX_PACKET = 1200
MIN_PACKET = 32 + 40 + 16
OUTER = struct.Struct("<4sB3x16sQ")
HEADER = struct.Struct("<4sBBHQQqIHH")
ENTRY = struct.Struct("<HBBHHid")
MAX_VALUES = (MAX_PACKET - MIN_PACKET - 8) // ENTRY.size  # 每个数据包最多几个点
UNKNOWN = -(1 << 31)
Point = tuple[int, int, str, str, str]
Value = tuple[int, int, int, int, float]


@dataclass(frozen=True)
class Packet:
    type: int
    source: str
    flags: int
    session: int
    seq: int
    sent_ms: int
    version: int
    sample_ms: int = 0
    values: tuple[Value, ...] = ()
    part: int = 1
    total: int = 1
    points: tuple[Point, ...] = ()
    heartbeat: dict | None = None
    alarm: dict | None = None
    alarm_status: dict | None = None


def _integer(value, low=0, high=(1 << 63) - 1):
    return type(value) is int and low <= value <= high


def _text(value, limit):
    if not isinstance(value, str) or len(value) > limit or "\0" in value:
        return False
    value.encode("utf-8")  # 拒绝 JSON 转义出来的孤立代理码
    return True


def _ident(value):
    return isinstance(value, str) and ALARM_ID.fullmatch(value) is not None


def _alarm_fields(t, flags, version, count, obj):
    if version or count != 1 or not isinstance(obj, dict):
        raise ValueError("alarm header")
    get = obj.get
    if t == ALARM:
        ordinary = get("kind") == "event"
        if (
            not _ident(get("eid"))
            or get("kind") not in ("in", "out", "ack", "event")
            or type(get("active")) is not bool
            or type(get("acked")) is not bool
            or (ordinary and (get("key") != "" or get("active") or get("acked")))
            or (not ordinary and not _ident(get("key")))
            or not _integer(get("at"))
            or not _integer(get("since"))
            or not _integer(get("sev"), 1, 1000)
            or not _text(get("text"), 300)
            or not all(_text(get(k), 80) for k in ALARM_NAMES)
        ):
            raise ValueError("alarm")
        names = ("eid", "key", "kind", "active", "acked", "at", "since", "sev", "text", *ALARM_NAMES)
        return dict(alarm={k: obj[k] for k in names})

    keys, snap, part, total = get("keys"), get("snap"), get("part"), get("total")
    if (
        flags
        or get("state") not in ("running", "connecting", "error")
        or not _text(get("error"), 300)
        or not _integer(get("active"), 0, 2147483647)
        or not _integer(snap)
        or not _integer(total, 0, 65535)
        or not _integer(part, 0, total)
        or not isinstance(keys, list)
        or len(keys) > 50
        or not all(map(_ident, keys))
        or len(set(keys)) != len(keys)
        or (not snap and (part or total or keys))
        or (snap and (not part or not len(keys) <= get("active") <= len(keys) + 50 * (total - 1)))
    ):
        raise ValueError("alarm status")
    names = ("state", "error", "active", "snap", "part", "total", "keys")
    return dict(alarm_status={k: obj[k] for k in names})


def point_bytes(point: Point) -> bytes:
    index, kind, *names = point
    data = bytearray(struct.pack("<HB", index, kind))
    for name in names:
        raw = name.encode("utf-8")
        data.extend(struct.pack("<H", len(raw)))
        data.extend(raw)
    return bytes(data)


def table_version(points) -> int:
    return zlib.crc32(b"".join(map(point_bytes, sorted(points))))


def _normalized(kind, quality, value):
    if kind not in (0, 1, 2):
        raise ValueError("type")
    if not kind or quality & 0xC0 != 0xC0 or not math.isfinite(value):
        return 0, 0.0
    if kind == 2 and value not in (0, 1):
        raise ValueError("bool")
    return kind, value


def _cipher(key, source, salt):
    if len(key) != 32:
        raise ValueError("key")
    return AESGCM(HKDF(SHA256(), 32, salt, b"MICA-WINCC-V4" + source.encode()).derive(key))


class Sealer:
    """发送端（模拟采集机和测试用）：同一个 salt 下计数器只增不减，nonce 不重复"""

    def __init__(self, key, source, salt=None, counter=0):
        self.source, self.counter, self.salt = source, counter, salt or os.urandom(16)
        self.cipher = _cipher(key, source, self.salt)

    def seal(self, plain):
        self.counter += 1
        head = OUTER.pack(b"MWC4", ord(self.source), self.salt, self.counter)
        return head + self.cipher.encrypt(bytes(4) + head[24:], plain, head)


class Opener:
    """接收端，每个来源一个。校验通过才记住会话，乱发的 salt 不占内存；重复的计数器拒收（防重放）。

    只记最近 32 个会话、每个往回 4096 个包。更早的重放靠业务规则挡：历史先到先得、实时值不倒退、心跳序号只增。
    """

    WINDOW = 4096

    def __init__(self, key, source):
        self.key, self.source, self.sessions = key, source, OrderedDict()

    def open(self, raw):
        if not MIN_PACKET <= len(raw) <= MAX_PACKET:
            raise ValueError("length")
        head = raw[:32]
        magic, source, salt, counter = OUTER.unpack(head)
        if magic != b"MWC4" or chr(source) != self.source or any(raw[5:8]) or not counter:
            raise ValueError("header")
        cipher, high, seen = self.sessions.get(salt) or (_cipher(self.key, self.source, salt), 0, 0)
        age = high - counter
        if age >= self.WINDOW or (age >= 0 and seen >> age & 1):
            raise ValueError("replay")
        try:
            plain = cipher.decrypt(bytes(4) + head[24:], raw[32:], head)
        except InvalidTag as exc:
            raise ValueError("signature") from exc
        if age < 0:
            # 向前跳得很远时不能真的左移那么多位
            seen = (seen << -age | 1) & ((1 << self.WINDOW) - 1) if -age < self.WINDOW else 1
            high = counter
        else:
            seen |= 1 << age
        self.sessions[salt] = cipher, high, seen
        self.sessions.move_to_end(salt)
        if len(self.sessions) > 32:
            self.sessions.popitem(last=False)
        return _parse(plain, self.source)


def encode(p: Packet, sealer: Sealer) -> bytes:
    if (
        p.source != sealer.source or len(p.source) != 1 or not "A" <= p.source <= "Z"
        or not _integer(p.type, 1, 5) or not _integer(p.flags, 0, 3)
        or not _integer(p.session, 0, 2**64 - 1) or not _integer(p.seq, 1, 2**64 - 1)
        or not _integer(p.sent_ms, -(2**63)) or not _integer(p.version, 0, 2**32 - 1)
    ):
        raise ValueError("header")
    if p.type == DATA:
        body = bytearray(struct.pack("<q", p.sample_ms))
        count = len(p.values)
        if not count:
            raise ValueError("empty data")
        for i, k, q, delta, val in p.values:
            k, val = _normalized(k, q, val)
            body.extend(ENTRY.pack(i, k, 0, q, 0, max(UNKNOWN, min(delta, 2147483647)), val))
    elif p.type == TABLE:
        if not 1 <= p.part <= p.total <= 65535:
            raise ValueError("parts")
        body = struct.pack("<HH", p.part, p.total) + b"".join(map(point_bytes, p.points))
        count = len(p.points)
    elif p.type == HEARTBEAT:
        body = json.dumps(p.heartbeat, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
        count = 0
    elif p.type in (ALARM, ALARM_STATUS):
        obj = p.alarm if p.type == ALARM else p.alarm_status
        count = 1
        _alarm_fields(p.type, p.flags, p.version, count, obj)
        body = json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    else:
        raise ValueError("packet type")
    raw = HEADER.pack(b"MWC4", p.type, ord(p.source), p.flags, p.session, p.seq, p.sent_ms, p.version, count, 0) + body
    if len(raw) + 32 + 16 > MAX_PACKET:
        raise ValueError("length")
    return sealer.seal(raw)


def _table(body, count):
    part, total = struct.unpack_from("<HH", body)
    if not 1 <= part <= total:
        raise ValueError("parts")
    offset, points = 4, []
    for _ in range(count):
        index, kind = struct.unpack_from("<HB", body, offset)
        offset += 3
        names = []
        for _ in range(3):
            (length,) = struct.unpack_from("<H", body, offset)
            offset += 2
            name = body[offset : offset + length].decode()
            if "\0" in name:
                raise ValueError("text")
            names.append(name)
            offset += length
        if kind not in (1, 2) or not names[0]:
            raise ValueError("point")
        points.append((index, kind, *names))
    if offset != len(body):
        raise ValueError("length")
    return dict(part=part, total=total, points=tuple(points))


def _parse(raw: bytes, source: str) -> Packet:
    magic, t, src, flags, session, seq, sent, version, count, reserved = HEADER.unpack_from(raw)
    if magic != b"MWC4" or reserved or flags & ~3 or chr(src) != source or not seq:
        raise ValueError("header")
    body = raw[40:]
    try:
        if t == DATA:
            if not count or len(body) != 8 + count * ENTRY.size:
                raise ValueError("length")
            values = []
            for i, k, pad, q, pad2, delta, val in ENTRY.iter_unpack(body[8:]):
                if pad or pad2:
                    raise ValueError("reserved")
                k, val = _normalized(k, q, val)
                values.append((i, k, q, delta, val))
            fields = dict(sample_ms=struct.unpack_from("<q", body)[0], values=tuple(values))
        elif t == TABLE:
            fields = _table(body, count)
        elif t == HEARTBEAT:
            hb = json.loads(body.decode())
            if (
                count > 1
                or not isinstance(hb, dict)
                or hb.get("state") not in ("running", "connecting", "error")
                or hb.get("protocol") not in ("da", "ua")
                or any(type(hb.get(k)) is not int or not 0 <= hb[k] <= 65536 for k in ("points", "good"))
                or not isinstance(hb.get("error", ""), str)
            ):
                raise ValueError("heartbeat")
            hb.get("error", "").encode("utf-8")
            fields = dict(heartbeat=hb)
        elif t in (ALARM, ALARM_STATUS):
            fields = _alarm_fields(t, flags, version, count, json.loads(body.decode()))
        else:
            raise ValueError("packet type")
    except (struct.error, RecursionError) as exc:
        raise ValueError("payload") from exc
    return Packet(t, chr(src), flags, session, seq, sent, version, **fields)
