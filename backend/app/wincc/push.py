"""每个已启用的目标一个定时任务。测试和定时发送共用互斥、地址校验和取数。"""

import asyncio
import hashlib
import hmac
import json
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from ipaddress import IPv6Address, ip_address
from urllib.parse import urlsplit

import httpx
from sqlalchemy import select

from .. import audit, secretbox
from ..db import SessionLocal, begin_sqlite_write
from ..models import WinccOutPush
from . import output
from .receiver import millis

_TIMEOUT = 5
_dns = ThreadPoolExecutor(max_workers=20, thread_name_prefix="wincc_dns")
_lock = threading.Lock()
_running = set()
_scheduler = None


def _check_ip(addr):
    ip = ip_address(addr)
    if isinstance(ip, IPv6Address):
        ip = ip.ipv4_mapped or ip
    if ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast:
        raise ValueError("address")
    return str(ip)


def _target(url):
    parsed = urlsplit(url)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None
            or parsed.port == 0 or "%" in parsed.netloc or "\\" in parsed.netloc
            or any(ord(c) < 32 or c.isspace() for c in url)):
        raise ValueError("url")
    target = httpx.URL(url)
    host = target.raw_host.decode("ascii").lower().rstrip(".")
    if target.userinfo or not host or host == "localhost" or host.endswith(".localhost"):
        raise ValueError("host")
    try:
        ip = ip_address(host)
    except ValueError:
        # 单独的有界线程池，系统 DNS 阻塞时不占住发送线程超过本次时限。
        future = _dns.submit(socket.getaddrinfo, host, target.port or (443 if target.scheme == "https" else 80),
                             type=socket.SOCK_STREAM)
        try:
            addresses = future.result(timeout=_TIMEOUT)
        finally:
            future.cancel()
        checked = [_check_ip(row[4][0]) for row in addresses]
        if not checked:
            raise socket.gaierror()
        return target, checked[0]
    return target, _check_ip(ip)


def validate_url(url):
    try:
        _target(url)
    except (ValueError, httpx.InvalidURL, OSError) as exc:
        raise ValueError("url") from exc


async def _post(target, address, body, headers):
    # 连接已检查的数字地址，不再查域名。Host、TLS 证书校验和 SNI 仍用原域名。
    headers["Host"] = target.netloc.decode("ascii")
    async with httpx.AsyncClient(timeout=_TIMEOUT, trust_env=False, follow_redirects=False) as client:
        async with client.stream("POST", target.copy_with(host=address), content=body, headers=headers,
                                 extensions={"sni_hostname": target.raw_host.decode("ascii")}) as response:
            return response.status_code


def send(row, values, at):
    url = secretbox.decrypt(row.url_enc)
    secret = secretbox.decrypt(row.secret_enc) if row.secret_enc else None
    if not url or row.secret_enc and not secret:
        return "decrypt"
    payload = dict(schema="mica-wincc-out/1", sent_at=at, push_id=row.id, values=values)
    body = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    headers = {"Content-Type": "application/json"}
    if secret:
        timestamp = str(at)
        signature = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256)
        headers.update({"X-MICA-Timestamp": timestamp, "X-MICA-Signature": "sha256=" + signature.hexdigest()})
    deadline = time.monotonic() + _TIMEOUT
    try:
        target, address = _target(url)
        code = asyncio.run(asyncio.wait_for(_post(target, address, body, headers), deadline - time.monotonic()))
    except (TimeoutError, httpx.TimeoutException):
        return "timeout"
    except socket.gaierror:
        return "dns"
    except (httpx.InvalidURL, ValueError):
        return "address"
    except (httpx.HTTPError, OSError):
        return "connection"
    if 300 <= code < 400:
        return "redirect"
    return None if 200 <= code < 300 else f"HTTP {code}"


def _job_id(ident):
    return f"wincc_out_{ident}"


def _schedule(row):
    _scheduler.add_job(run, "interval", seconds=row.interval_s, id=_job_id(row.id), args=[row.id],
                       executor="wincc_out", max_instances=1, coalesce=True, replace_existing=True)


def start(scheduler):
    global _scheduler
    with _lock, SessionLocal() as db:
        _scheduler = scheduler
        scheduler.add_executor("threadpool", alias="wincc_out", max_workers=20)
        for row in db.scalars(select(WinccOutPush).where(WinccOutPush.enabled)):
            _schedule(row)


def stop():
    global _scheduler
    with _lock:
        _scheduler = None


def refresh(ident):
    # 只在配置提交后重新读取；最后一个目标关闭后没有轮询。
    with _lock:
        if _scheduler is None:
            return
        with SessionLocal() as db:
            row = db.get(WinccOutPush, ident)
            if row and row.enabled:
                _schedule(row)
            elif job := _scheduler.get_job(_job_id(ident)):
                job.remove()


def _backoff(ident, interval, error):
    with _lock:
        job = _scheduler and _scheduler.get_job(_job_id(ident))
        if job:
            previous = job.trigger.interval.total_seconds()
            delay = max(interval, min(300, previous * 2)) if error else interval
            if delay != previous:
                job.reschedule(trigger="interval", seconds=delay)


def run(ident, uid=None):
    with _lock:
        if ident in _running:
            return "busy"
        _running.add(ident)
    try:
        with SessionLocal() as db:
            row = db.get(WinccOutPush, ident)
            if row is None or uid is None and not row.enabled:
                return "missing"
            values = output.latest(db, row)
        at = millis()
        # 发请求时不占数据库连接。配置在途中被换掉时不覆盖新目标的状态。
        error = send(row, values, at)
        with SessionLocal.begin() as db:
            begin_sqlite_write(db)
            current = db.get(WinccOutPush, ident, with_for_update=True)
            same = current and current.url_enc == row.url_enc
            if same:
                current.last_try_at = at
                current.last_error = error
                if not error:
                    current.last_ok_at = millis()
            if uid is not None:
                audit.log(db, user_id=uid, entity="wincc_out_push", entity_id=ident, action="test",
                          new=dict(ok=not error, error=error))
        if same and uid is None:
            _backoff(ident, row.interval_s, error)
        return error
    finally:
        with _lock:
            _running.discard(ident)
