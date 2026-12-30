"""本地模拟采集机。设置环境变量 WINCC_KEY_A、WINCC_KEY_B 后运行：
python tools/wincc_sim.py --points 500 --sources A,B --drop 0.1 --alarms
本机联调也可直接从当前开发库读取已配置的密钥，绝不打印密钥。
"""

import argparse
import base64
import heapq
import math
import os
import random
import socket
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.wincc import protocol as v4


def get_key(source):
    key = os.getenv("WINCC_KEY_" + source)
    if not key:
        from app import secretbox
        from app.db import SessionLocal
        from app.models import WinccSource

        with SessionLocal() as db:
            row = db.get(WinccSource, source)
            key = secretbox.decrypt(row.key_enc) if row and row.key_enc else None
    if not key or len(base64.b64decode(key, validate=True)) != 32:
        raise SystemExit(f"请设置 WINCC_KEY_{source}（32 字节的 base64）")
    return base64.b64decode(key)


def points(source, n):
    result = []
    for i in range(n):
        tag, kind, alias, unit = (("PUMP", 2, "泵", ""), ("LEVEL", 1, "液位", "m"), ("FLOW", 1, "流量", "m³/h"))[i % 3]
        no = i // 3 + 1
        result.append((i + 1, kind, f"DEMO_{source}_{tag}_{no:04}", f"{alias} {no}", unit))
    return result


def samples(tags, sec):
    result = []
    for i, kind, *_ in tags:
        group, field = divmod(i - 1, 3)
        t = sec + 79 * group
        running = t % 360 < 270
        value = (
            float(running),
            4 + 1.3 * math.sin(t / 230) + random.gauss(0, 0.008),
            max(0, 85 + 6 * math.sin(t / 35) + random.gauss(0, 1.5)) if running else 0,
        )[field]
        good = random.random() >= 0.003
        result.append((i, kind if good else 0, 192 if good else 0, -random.randrange(80), value))
    return result


def alarms(send, src, first, sec):
    # 两台泵交错出现、确认、恢复，每轮另有一条普通事件。
    elapsed = sec - first
    keys = []
    for pump in (1, 2):
        age = elapsed - 15 * (pump - 1)
        if age < 0:
            continue
        phase = age % 40
        key = f"{pump:016x}"
        if phase < 30:
            keys.append(key)
        kind = {0: "in", 10: "ack", 20: "event", 30: "out"}.get(phase)
        if kind:
            ordinary = kind == "event"
            send(src, v4.ALARM, alarm=dict(
                eid=f"{sec * 10 + pump:016x}", key="" if ordinary else key, kind=kind,
                active=not ordinary and phase < 30, acked=kind in ("ack", "out"), at=sec * 1000,
                since=0 if ordinary else (sec - phase) * 1000, sev=100 if ordinary else 800,
                text=f"{pump} 号泵切换备用" if ordinary else f"{pump} 号泵电机温度过高",
                src=f"DEMO_{src}_PUMP_{pump:04}", cond="" if ordinary else "High",
                cls="Event" if ordinary else "Alarm", typ="Pump", area="DEMO_" + src,
            ))
    if elapsed % 10 == 0:
        snap = elapsed // 60 + 1 if elapsed % 60 == 0 else 0
        send(src, v4.ALARM_STATUS, alarm_status=dict(
            state="running", error="", active=len(keys), snap=snap,
            part=int(bool(snap)), total=int(bool(snap)), keys=keys if snap else [],
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--points", type=int, default=500, help="所有来源合计点数")
    parser.add_argument("--sources", default="A,B")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5100)
    parser.add_argument("--drop", type=float, default=0.0)
    parser.add_argument("--alarms", action="store_true", help="同时模拟故障消息和快照")
    opt = parser.parse_args()
    sources = opt.sources.split(",")
    if (
        not 0 <= opt.drop <= 1
        or not len(sources) <= opt.points <= 65535
        or any(len(s) != 1 or not "A" <= s <= "Z" for s in sources)
        or len(set(sources)) != len(sources)
    ):
        parser.error("检查点数、丢包率和来源代号")
    tags = {s: points(s, (opt.points + i) // len(sources)) for i, s in enumerate(sources)}
    sealers = {s: v4.Sealer(get_key(s), s) for s in sources}
    versions = {s: v4.table_version(tags[s]) for s in sources}
    session = time.time_ns() // 1_000_000
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    queue = []
    seq = 0

    def send(p):
        if random.random() >= opt.drop:
            sock.sendto(v4.encode(p, sealers[p.source]), (opt.host, opt.port))

    def packet(src, typ, **fields):
        nonlocal seq
        seq += 1
        version = 0 if typ in (v4.ALARM, v4.ALARM_STATUS) else versions[src]
        p = v4.Packet(typ, src, 0, session, seq, sec * 1000, version, **fields)
        send(p)
        if typ in (v4.DATA, v4.ALARM):
            for delay in (2, 60, 900):
                heapq.heappush(queue, (sec + delay, seq, p))

    sec = int(time.time())
    first = sec
    while True:
        for s, items in tags.items():
            if opt.alarms:
                alarms(packet, s, first, sec)
            if (sec - first) % 30 == 0:
                chunks = [tuple(items[i : i + 20]) for i in range(0, len(items), 20)]
                for part, chunk in enumerate(chunks, 1):
                    packet(s, v4.TABLE, part=part, total=len(chunks), points=chunk)
            values = samples(items, sec)
            for i in range(0, len(values), v4.MAX_VALUES):
                packet(s, v4.DATA, sample_ms=sec * 1000, values=tuple(values[i : i + v4.MAX_VALUES]))
            if (sec - first) % 5 == 0:
                packet(
                    s,
                    v4.HEARTBEAT,
                    heartbeat=dict(
                        protocol="da" if s == "A" else "ua",
                        state="running",
                        error="",
                        points=len(items),
                        good=sum(x[1] != 0 for x in values),
                        period_ms=1000,
                        spool_oldest=first * 1000,
                        app="DEMO_1",
                    ),
                )
        while queue and queue[0][0] <= sec:
            _, _, p = heapq.heappop(queue)
            send(replace(p, flags=1, sent_ms=sec * 1000))
        sec += 1
        time.sleep(max(0, sec - time.time()))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
