"""发到飞书群：自定义机器人的 Webhook（用户 2026-12-15：「每周报表固定发到我的飞书上」）。

为什么用群机器人：不用在飞书开放平台建应用、不用公司管理员审批。用户自己建一个群（只有自己也行），
群设置 → 群机器人 → 添加「自定义机器人」，把 Webhook 地址（和可选的「签名校验」密钥）填到系统里。
地址和密钥等于密码（谁拿到都能往群里发消息），和 AI 的 API Key 一样加密存库（secretbox）。

只接受飞书 / Lark 官方的机器人地址（https://open.feishu.cn/open-apis/bot/v2/hook/…），
免得被填成内网别的地址、让服务器去访问它。
"""

import base64
import hashlib
import hmac
import time
from urllib.parse import urlsplit

import httpx
from sqlalchemy.orm import Session

from . import secretbox, translation_service
from .models import AppSetting

KEY = "feishu_webhook"
HOSTS = ("open.feishu.cn", "open.larksuite.com")
PATH_PREFIX = "/open-apis/bot/v2/hook/"
TIMEOUT = 20.0


class FeishuError(Exception):
    pass


def validate_url(url: str) -> str:
    url = (url or "").strip()
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.hostname not in HOSTS or parts.port not in (None, 443)
            or not parts.path.startswith(PATH_PREFIX) or len(parts.path) <= len(PATH_PREFIX)
            or parts.username or parts.password):
        raise ValueError("invalid feishu webhook")
    return url


def _row(db: Session) -> dict:
    row = db.get(AppSetting, KEY)
    return row.value if row is not None and isinstance(row.value, dict) else {}


def config(db: Session) -> tuple[str | None, str | None]:
    """(Webhook 地址, 签名密钥)；没设置为 (None, None)。改了 SECRET_KEY 解不开也算没设置。"""
    v = _row(db)
    url = secretbox.decrypt(v["url_enc"]) if v.get("url_enc") else None
    secret = secretbox.decrypt(v["secret_enc"]) if v.get("secret_enc") else None
    return url, secret


def hint(db: Session) -> str | None:
    """页面上显示的提示：只给地址最后 4 位，不给完整地址。"""
    url, _ = config(db)
    return f"…{url[-4:]}" if url else None


def has_secret(db: Session) -> bool:
    return bool(config(db)[1])


def save(db: Session, *, url: str | None, secret: str | None) -> None:
    """url / secret 为 None = 不改；空字符串 = 清掉。清掉地址时密钥一起清掉。"""
    v = dict(_row(db))
    if url is not None:
        if url.strip():
            v["url_enc"] = secretbox.encrypt(validate_url(url))
        else:
            v.pop("url_enc", None)
            v.pop("secret_enc", None)
    if secret is not None and "url_enc" in v:
        if secret.strip():
            v["secret_enc"] = secretbox.encrypt(secret.strip())
        else:
            v.pop("secret_enc", None)
    row = db.get(AppSetting, KEY)
    if row is None:
        db.add(AppSetting(key=KEY, value=v))
    else:
        row.value = v


def _sign(secret: str, ts: int) -> str:
    # 飞书的签名：以「时间戳 + 换行 + 密钥」为 key 对空字符串做 HmacSHA256，再 Base64
    mac = hmac.new(f"{ts}\n{secret}".encode(), b"", hashlib.sha256).digest()
    return base64.b64encode(mac).decode()


def post_message(url: str, secret: str | None, title: str, lines: list[list[dict]]) -> None:
    """发一条富文本（post）消息。lines = 段落列表，每段是飞书的元素列表（text / a）。失败抛 FeishuError。"""
    body: dict = {"msg_type": "post", "content": {"post": {"zh_cn": {"title": title, "content": lines}}}}
    if secret:
        ts = int(time.time())
        body |= {"timestamp": str(ts), "sign": _sign(secret, ts)}
    try:
        with translation_service.client_factory() as client:
            r = client.post(url, json=body, timeout=TIMEOUT)
    except (httpx.HTTPError, httpx.InvalidURL) as e:
        raise FeishuError(f"network: {type(e).__name__}") from None
    try:
        j = r.json()
    except ValueError:
        j = {}
    code = j.get("code", j.get("StatusCode")) if isinstance(j, dict) else None
    if r.status_code != 200 or type(code) is not int or code != 0:
        msg = j.get("msg") if isinstance(j, dict) else None
        raise FeishuError(f"feishu {r.status_code} code={code}: {str(msg or r.text)[:150]}")
