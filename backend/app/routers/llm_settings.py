"""系统设置 → AI 接口（仅管理员）。"""

import json
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from .. import analysis, audit, llm_config, outbound, translation_service, translator
from ..db import SessionLocal, get_db
from ..models import AppSetting, User
from ..security import require_admin

router = APIRouter(prefix="/api/settings/llm", tags=["settings"])

SAMPLE = "3# 球磨机减速机轴承温度偏高，已通知机修。"


class FeatureIn(BaseModel):
    model: str = Field(default="", max_length=100)
    thinking: bool

    @field_validator("model", mode="before")
    @classmethod
    def strip_model(cls, value):
        return value.strip() if isinstance(value, str) else value


class FeatureOut(FeatureIn):
    key: str
    default_model: str
    default_thinking: bool


class LLMOut(BaseModel):
    provider: str
    base_url: str
    translate_model: str
    analysis_model: str
    api_key_set: bool
    api_key_hint: str
    source: str  # env / db
    presets: dict
    thinking_supported: bool
    features: list[FeatureOut]
    local: bool  # 接口在内网：AI 问答直接可用
    external_qa: bool  # 允许 AI 问答发给外部服务


class ExternalQaIn(BaseModel):
    allowed: bool


class LLMIn(BaseModel):
    provider: str = Field(pattern="^(deepseek|openai_compatible)$")
    base_url: str = Field(default="", max_length=300)
    translate_model: str = Field(min_length=1, max_length=100)
    analysis_model: str = Field(default="", max_length=100)
    api_key: str | None = Field(default=None, max_length=500)  # None = 不修改
    features: dict[str, FeatureIn] | None = None

    @field_validator("features")
    @classmethod
    def known_features(cls, values):
        if values and values.keys() - llm_config.FEATURES.keys():
            raise ValueError("unknown feature")
        return values

    def overrides(self) -> dict | None:
        if self.features is None:
            return None
        return {k: v.model_dump() for k, v in self.features.items()}


class Check(BaseModel):
    model: str
    thinking: bool
    features: list[str]
    ok: bool = False
    latency_ms: int = 0
    error: str | None = None


class TestOut(BaseModel):
    checks: list[Check] = Field(default_factory=list)
    ok: bool
    latency_ms: int
    model: str
    source_lang: str | None = None
    zh: str | None = None
    sr: str | None = None
    en: str | None = None
    error: str | None = None


class ModelsIn(BaseModel):
    provider: str = Field(pattern="^(deepseek|openai_compatible)$")
    base_url: str = Field(default="", max_length=300)
    api_key: str | None = Field(default=None, max_length=500)


def _out() -> LLMOut:
    c = llm_config.current()
    presets = {k: {kk: vv for kk, vv in v.items() if kk != "extra_body"} for k, v in llm_config.PRESETS.items()}
    for key, preset in presets.items():
        preset["thinking"] = "thinking" in llm_config.PRESETS[key]["extra_body"]
    with SessionLocal() as db:
        external_qa = outbound.external_qa_allowed(db)
    return LLMOut(local=outbound.is_local(c.base_url), external_qa=external_qa, thinking_supported=c.thinking_supported, features=[c.feature(k) for k in llm_config.FEATURES],
                  provider=c.provider, base_url=c.base_url, translate_model=c.translate_model,
                  analysis_model=c.analysis_model, api_key_set=bool(c.api_key),
                  api_key_hint=llm_config.key_hint(c.api_key), source=c.source, presets=presets)


def _candidate(body: LLMIn | ModelsIn) -> llm_config.LLMConfig:
    """用表单里的值组一个临时配置（不保存）。没填 Key 时，只有地址没换才沿用当前 Key。"""
    cur = llm_config.current()
    preset = llm_config.PRESETS[body.provider]
    try:
        base_url = llm_config.validate_base_url(body.base_url or preset["base_url"])
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    key = body.api_key.strip() if body.api_key else ""
    host_changed = llm_config.origin(base_url) != llm_config.origin(cur.base_url)
    if not key:
        if host_changed:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "api_key required when changing the API host")
        key = cur.api_key
    features = body.overrides() if isinstance(body, LLMIn) else None
    return llm_config.LLMConfig(
        provider=body.provider, base_url=base_url, api_key=key,
        translate_model=getattr(body, "translate_model", "").strip() or preset["translate_model"],
        analysis_model=getattr(body, "analysis_model", "").strip(),
        features=llm_config.overrides(cur.features, features, host_changed),
        extra_body=dict(preset["extra_body"]), source="test")


@router.get("", response_model=LLMOut)
def get_llm(_: User = Depends(require_admin)):
    return _out()


@router.put("", response_model=LLMOut)
def put_llm(body: LLMIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    try:
        diff = llm_config.save(db, provider=body.provider, base_url=body.base_url,
                               translate_model=body.translate_model, analysis_model=body.analysis_model,
                               api_key=body.api_key, features=body.overrides())
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    audit.log(db, user_id=admin.id, action="update", entity="setting", entity_id="llm",
              old=diff["old"], new=diff["new"])  # 不记录 Key 本身
    db.commit()
    llm_config.invalidate()
    return _out()


@router.delete("", response_model=LLMOut)
def reset_llm(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """恢复默认（.env 里的 DeepSeek 配置）。"""
    old = llm_config.current().features
    llm_config.reset(db)
    audit.log(db, user_id=admin.id, action="reset", entity="setting", entity_id="llm",
              old={"features": old}, new={"features": {}})
    db.commit()
    llm_config.invalidate()
    return _out()


@router.put("/external-qa", response_model=LLMOut)
def put_external_qa(body: ExternalQaIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    old = outbound.external_qa_allowed(db)
    row = db.get(AppSetting, outbound.QA_KEY)
    if row is None:
        db.add(AppSetting(key=outbound.QA_KEY, value=body.allowed))
    else:
        row.value = body.allowed
    if old != body.allowed:
        audit.log(db, user_id=admin.id, action="update", entity="setting", entity_id=outbound.QA_KEY,
                  old={"allowed": old}, new={"allowed": body.allowed})
    db.commit()
    return _out()


def _parse_check(text):
    result = json.loads(text)
    if not isinstance(result, dict):
        raise ValueError("expected json object")
    return result


def _check(cfg, check, glossary):
    start = time.monotonic()
    sample = None
    try:
        if "translate" in check.features:
            with translation_service.client_factory() as client:
                sample = translator.translate(SAMPLE, glossary, client=client, cfg=cfg, timeout=60, retries=0)
        else:
            analysis.call_model([{"role": "user", "content": 'Return only this json object: {"ok":true}'}],
                                feature=check.features[0], parse=_parse_check, attempts=1, cfg=cfg, timeout=60)
        check.ok = True
    except Exception as e:  # noqa: BLE001  一组的异常不能让其他模型的测试结果丢失
        check.error = llm_config.error_text(cfg, e)
    check.latency_ms = int((time.monotonic() - start) * 1000)
    return sample


@router.post("/test", response_model=TestOut)
def test_llm(body: LLMIn, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """每种实际使用的模型和思考组合只测一次，第一组用翻译示例。"""
    cfg = _candidate(body)
    if not cfg.api_key:
        return TestOut(ok=False, latency_ms=0, model=cfg.use("translate")[0], error="AI API not configured")
    groups = {}
    for key in llm_config.FEATURES:
        model, extra = cfg.use(key)
        thinking = llm_config.thinking_enabled(extra)
        groups.setdefault((model, thinking), []).append(key)
    checks = [Check(model=m, thinking=t, features=keys) for (m, t), keys in groups.items()]
    glossary = translation_service.load_glossary(db)
    with ThreadPoolExecutor(max_workers=len(checks)) as pool:
        jobs = [pool.submit(_check, cfg, check, glossary) for check in checks]
        sample = jobs[0].result()
        for job in jobs[1:]:
            job.result()
    first = checks[0]
    result = TestOut(ok=all(c.ok for c in checks), latency_ms=first.latency_ms, model=first.model,
                     error=first.error, checks=checks)
    if sample:
        result.source_lang, result.zh, result.sr, result.en = sample.source_lang, sample.zh, sample.sr, sample.en
    return result


@router.post("/models", response_model=list[str])
def list_models(body: ModelsIn, _: User = Depends(require_admin)):
    """从接口的 /models 读取可用模型列表（OpenAI 兼容格式）。"""
    cfg = _candidate(body)
    if not cfg.api_key:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "api_key required")
    try:
        with translation_service.client_factory() as c:
            r = c.get(cfg.base_url.rstrip("/") + "/models", headers={"Authorization": f"Bearer {cfg.api_key}"},
                      timeout=15)
    except httpx.HTTPError as e:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"cannot reach API: {llm_config.error_text(cfg, e)}")
    if r.status_code != 200:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"HTTP {r.status_code}: {llm_config.error_text(cfg, r.text, 200)}")
    try:
        return sorted(m["id"] for m in r.json().get("data", []) if isinstance(m, dict) and m.get("id"))
    except (ValueError, AttributeError):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "unexpected /models response")
