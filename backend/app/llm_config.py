"""AI 接口配置：管理员可在「系统设置」里改接口地址、Key、模型；没改过的用 .env 里的默认值（DeepSeek）。

只开放这几项。提示词、temperature、超时、重试等「基本设置」不在这里，保持不变。
"""

import json
import threading
from dataclasses import dataclass, field
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from . import secretbox
from .config import get_settings
from .db import SessionLocal, begin_sqlite_write
from .models import AppSetting

KEY = "llm"

# 页面顺序：默认模型、默认是否思考
FEATURES = {
    "translate": ("translate_model", False),
    "drawing": ("translate_model", False),
    "assistant": ("translate_model", False),
    "import": ("translate_model", False),
    "analysis": ("analysis_model", True),
    "experience": ("analysis_model", True),
    "exam_suggest": ("analysis_model", True),
    "exam_comments": ("analysis_model", True),
    "wincc_report": ("analysis_model", True),
}

# 预设：DeepSeek 需要显式关闭思考模式；其他 OpenAI 兼容接口不加附加参数（别家不认识 thinking 参数会报错）
PRESETS = {
    "deepseek": {
        "base_url": "https://api.deepseek.com",
        "translate_model": "deepseek-flash",
        "analysis_model": "deepseek-v4-pro",
        "extra_body": {"thinking": {"type": "disabled"}},
    },
    "openai_compatible": {
        "base_url": "",
        "translate_model": "",
        "analysis_model": "",
        "extra_body": {},
    },
}


@dataclass
class LLMConfig:
    provider: str
    base_url: str
    api_key: str
    translate_model: str
    analysis_model: str
    extra_body: dict = field(default_factory=dict)
    source: str = "env"  # env：用 .env 默认；db：管理员在后台改过
    features: dict = field(default_factory=dict)

    @property
    def thinking_supported(self) -> bool:
        return "thinking" in self.extra_body

    def feature(self, key: str) -> dict:
        source, thinking = FEATURES[key]
        override = self.features.get(key, {})
        return {"key": key, "model": override.get("model", ""), "thinking": override.get("thinking", thinking),
                "default_model": getattr(self, source) or self.translate_model, "default_thinking": thinking}

    def use(self, key: str) -> tuple[str, dict]:
        f = self.feature(key)
        extra = dict(self.extra_body) if FEATURES[key][0] == "translate_model" else {}
        if self.thinking_supported:
            extra["thinking"] = {"type": "enabled" if f["thinking"] else "disabled"}
        return f["model"] or f["default_model"], extra

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.base_url and self.translate_model)


def thinking_enabled(body: dict) -> bool:
    return body.get("thinking", {}).get("type") == "enabled"


def env_default() -> LLMConfig:
    s = get_settings()
    raw = s.deepseek_extra_body.strip()
    return LLMConfig(
        provider="deepseek",
        base_url=s.deepseek_base_url,
        api_key=s.deepseek_api_key,
        translate_model=s.deepseek_model,
        analysis_model=PRESETS["deepseek"]["analysis_model"],
        extra_body=json.loads(raw) if raw else {},
        source="env",
    )


_cache: dict | None = None  # 数据库里的覆盖值（未解密的原始 JSON）；None 表示还没读
_lock = threading.Lock()


def _db_value() -> dict:
    global _cache
    with _lock:
        if _cache is None:
            with SessionLocal() as db:
                row = db.get(AppSetting, KEY)
                _cache = dict(row.value) if row and row.value else {}
        return _cache


def invalidate() -> None:
    global _cache
    with _lock:
        _cache = None


def current() -> LLMConfig:
    """当前生效的配置：数据库覆盖值优先，否则用 .env。"""
    v = _db_value()
    if not v:
        return env_default()
    preset = PRESETS.get(v.get("provider"), PRESETS["openai_compatible"])
    base_url = v.get("base_url") or preset["base_url"]
    key = secretbox.decrypt(v["api_key_enc"]) if v.get("api_key_enc") else None
    if key is None and origin(base_url) == origin(get_settings().deepseek_base_url):
        key = get_settings().deepseek_api_key  # 同一个服务才用 .env 里的 Key，绝不把它发给别的地址
    # 旧版保存的空分析模型按服务商预设读取；新配置留空跟随翻译模型。
    analysis_model = v.get("analysis_model", "")
    if "features" not in v and not analysis_model:
        analysis_model = preset["analysis_model"]
    return LLMConfig(
        provider=v.get("provider", "openai_compatible"),
        base_url=base_url,
        api_key=key or "",
        translate_model=v.get("translate_model") or preset["translate_model"],
        analysis_model=analysis_model,
        features=v.get("features", {}),
        extra_body=dict(preset["extra_body"]),
        source="db",
    )


def origin(url: str) -> tuple[str, str, int]:
    p = urlparse(url)
    port = p.port if p.port is not None else (443 if p.scheme == "https" else 80)
    return p.scheme, p.hostname or "", port


def error_text(cfg: LLMConfig, value, limit: int = 500) -> str:
    """上游可能回显 Authorization，必须先隐藏完整 Key 再截断。"""
    text = str(value)
    if cfg.api_key:
        text = text.replace(cfg.api_key, "***")
    return text[:limit]


def key_hint(key: str) -> str:
    return f"…{key[-4:]}" if len(key) >= 8 else ("…" if key else "")


def validate_base_url(url: str) -> str:
    url = url.strip().rstrip("/")
    try:
        scheme, host, port = origin(url)
    except ValueError:
        raise ValueError("base_url must be http(s)://host[/path]") from None
    if scheme not in ("http", "https") or not host or not port:
        raise ValueError("base_url must be http(s)://host[/path]")
    return url


def overrides(old: dict, features: dict | None, host_changed: bool) -> dict:
    values = old if features is None else features
    result = {}
    for key, value in values.items():
        model = "" if host_changed and features is None else value.get("model", "")
        thinking = value.get("thinking", FEATURES[key][1])
        if model or thinking != FEATURES[key][1]:
            result[key] = {"model": model, "thinking": thinking}
    return result


def save(db: Session, *, provider: str, base_url: str, translate_model: str, analysis_model: str,
         api_key: str | None, features: dict | None = None) -> dict:
    """保存覆盖值。api_key=None 表示不改；空字符串表示清掉（改用 .env 里的 Key）。返回留痕用的摘要。"""
    if provider not in PRESETS:
        raise ValueError("unknown provider")
    begin_sqlite_write(db)
    row = db.get(AppSetting, KEY, with_for_update=True, populate_existing=True)
    old = dict(row.value) if row and row.value else {}
    new = {
        "provider": provider,
        "base_url": validate_base_url(base_url or PRESETS[provider]["base_url"]),
        "translate_model": translate_model.strip(),
        "analysis_model": analysis_model.strip(),
        "api_key_enc": old.get("api_key_enc"),
    }
    if not new["translate_model"]:
        raise ValueError("translate_model required")
    old_url = old.get("base_url") or get_settings().deepseek_base_url
    host_changed = origin(new["base_url"]) != origin(old_url)
    new["features"] = overrides(old.setdefault("features", {}), features, host_changed)
    if api_key is None and host_changed:
        # 换了服务地址却没填新 Key：不能把旧 Key 带到新地址
        raise ValueError("api_key required when changing the API host")
    if api_key is not None:
        new["api_key_enc"] = secretbox.encrypt(api_key.strip()) if api_key.strip() else None
    if row is None:
        db.add(AppSetting(key=KEY, value=new))
    else:
        row.value = new
    summary = {k: v for k, v in new.items() if k != "api_key_enc"}
    summary["api_key"] = "changed" if api_key is not None else "unchanged"
    return {"old": {k: v for k, v in old.items() if k != "api_key_enc"}, "new": summary}


def reset(db: Session) -> None:
    row = db.get(AppSetting, KEY)
    if row is not None:
        db.delete(row)
