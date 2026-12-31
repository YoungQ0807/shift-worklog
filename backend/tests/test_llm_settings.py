import json
from threading import Barrier

import httpx
import pytest
from sqlalchemy import select

from app import analysis, exam_comments, exam_suggest, llm_config, translation_service, translator
from app.db import SessionLocal
from app.models import AppSetting, AuditLog
from app.routers import document_reviews
from app.wincc import ai


class Recorder:
    def __init__(self):
        self.reqs = []
        self.fail = False
        self.fail_model = None
        self.messages = []
        self.barrier = None

    def __call__(self, request: httpx.Request):
        self.reqs.append(request)
        if self.barrier:
            self.barrier.wait(timeout=5)
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "qwen-max"}, {"id": "gpt-4o-mini"}]})
        if self.fail:
            return httpx.Response(401, text="invalid key")
        body = json.loads(request.content)
        if body["model"] == self.fail_model:
            return httpx.Response(503, text=request.headers["authorization"])
        if self.messages:
            return httpx.Response(200, json={"choices": [{"message": self.messages.pop(0)}]})
        text = body["messages"][-1]["content"] if body["messages"] else "ok"
        out = {"source_lang": "zh", "zh": text, "sr": "Prevod", "en": "Translation"}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(out, ensure_ascii=False)}}]})


@pytest.fixture
def rec(monkeypatch):
    r = Recorder()
    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(r)))
    monkeypatch.setattr(translator.time, "sleep", lambda _: None)
    yield r


@pytest.fixture(autouse=True)
def _reset(client, admin_h):
    yield
    client.delete("/api/settings/llm", headers=admin_h)


OTHER = {"provider": "openai_compatible", "base_url": "https://llm.example.com/v1",
         "translate_model": "qwen-max", "analysis_model": "qwen-max"}


def test_default_and_permissions(client, admin_h, leader_h):
    assert client.get("/api/settings/llm", headers=leader_h).status_code == 403
    r = client.get("/api/settings/llm", headers=admin_h).json()
    assert r["source"] == "env" and r["provider"] == "deepseek" and r["translate_model"] == "deepseek-flash"
    assert r["presets"]["deepseek"]["analysis_model"] == "deepseek-v4-pro"


def test_switch_provider_requires_new_key(client, admin_h):
    r = client.put("/api/settings/llm", headers=admin_h, json=OTHER)
    assert r.status_code == 400 and "api_key" in r.text


def test_save_other_provider(client, admin_h, leader_h, rec):
    r = client.put("/api/settings/llm", headers=admin_h, json=OTHER | {"api_key": "sk-other-123456789"}).json()
    assert r["source"] == "db" and r["base_url"] == "https://llm.example.com/v1" and r["api_key_hint"] == "…6789"
    # Key 加密存库，留痕里没有 Key
    with SessionLocal() as db:
        raw = json.dumps(db.get(AppSetting, "llm").value)
        assert "sk-other" not in raw
        logs = db.scalars(select(AuditLog).where(AuditLog.entity_id == "llm")).all()
        assert logs and all("sk-other" not in (l.new_value or "") + (l.old_value or "") for l in logs)
    # 翻译请求发到新地址、新模型，而且不带 DeepSeek 的 thinking 参数
    t = client.post("/api/tasks", headers=leader_h, json={"client_id": "11111111-2222-3333-4444-555555555555",
                                                         "content": "换接口测试", "lang": "zh"})
    req = rec.reqs[-1]
    body = json.loads(req.content)
    assert str(req.url) == "https://llm.example.com/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer sk-other-123456789"
    assert body["model"] == "qwen-max" and "thinking" not in body
    assert body["temperature"] == 0.3 and body["response_format"] == {"type": "json_object"}  # 基本设置不变
    got = client.get(f"/api/tasks/{t.json()['id']}", headers=leader_h).json()
    assert got["content"]["en"] == "Translation"
    # 同一地址改模型，不填 Key → 保留原 Key
    r = client.put("/api/settings/llm", headers=admin_h, json=OTHER | {"translate_model": "gpt-4o-mini"}).json()
    assert r["api_key_hint"] == "…6789" and llm_config.current().translate_model == "gpt-4o-mini"


def test_deepseek_preset_keeps_thinking_off(client, admin_h, rec):
    client.put("/api/settings/llm", headers=admin_h, json={"provider": "deepseek", "base_url": "",
               "translate_model": "deepseek-v4-pro", "api_key": "sk-ds-abcdefgh"})
    c = llm_config.current()
    assert c.base_url == "https://api.deepseek.com" and c.extra_body == {"thinking": {"type": "disabled"}}
    assert c.translate_model == "deepseek-v4-pro"


def test_test_connection_and_models(client, admin_h, rec):
    r = client.post("/api/settings/llm/test", headers=admin_h, json=OTHER | {"api_key": "sk-test-00000000"}).json()
    assert r["ok"] and r["en"] == "Translation" and r["model"] == "qwen-max"
    assert client.get("/api/settings/llm", headers=admin_h).json()["source"] == "env"  # 测试不保存
    rec.fail = True
    r = client.post("/api/settings/llm/test", headers=admin_h, json=OTHER | {"api_key": "sk-bad-00000000"}).json()
    assert not r["ok"] and "401" in r["error"]
    m = client.post("/api/settings/llm/models", headers=admin_h, json={"provider": "openai_compatible",
                    "base_url": "https://llm.example.com/v1", "api_key": "sk-x-00000000"}).json()
    assert m == ["gpt-4o-mini", "qwen-max"]


def test_bad_url_and_reset(client, admin_h):
    r = client.put("/api/settings/llm", headers=admin_h, json=OTHER | {"base_url": "ftp://x", "api_key": "k" * 10})
    assert r.status_code == 400
    client.put("/api/settings/llm", headers=admin_h, json=OTHER | {"api_key": "sk-other-123456789"})
    r = client.delete("/api/settings/llm", headers=admin_h).json()
    assert r["source"] == "env" and r["provider"] == "deepseek"


def test_env_key_never_sent_to_other_host(monkeypatch):
    """.env 里的 DeepSeek Key 只用于 DeepSeek 地址。"""
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "deepseek_api_key", "sk-env-deepseek")
    llm_config.invalidate()
    monkeypatch.setattr(llm_config, "_db_value", lambda: {"provider": "openai_compatible",
                        "base_url": "https://evil.example.com", "translate_model": "m", "api_key_enc": None})
    assert llm_config.current().api_key == ""


URL = "/api/settings/llm"
DS = dict(provider="deepseek", translate_model="fast", analysis_model="pro", api_key="sk-local-123456")
KEYS = ["translate", "drawing", "assistant", "import", "analysis", "experience",
        "exam_suggest", "exam_comments", "wincc_report"]


def test_feature_defaults_and_legacy(client, admin_h, rec, monkeypatch):
    out = client.get(URL, headers=admin_h).json()
    assert out["thinking_supported"] and out["presets"]["deepseek"]["thinking"]
    assert not out["presets"]["openai_compatible"]["thinking"]
    assert out["features"] == [dict(key=k, model="", thinking=i >= 4, default_thinking=i >= 4,
                                    default_model=out["analysis_model" if i >= 4 else "translate_model"])
                               for i, k in enumerate(KEYS)]
    monkeypatch.setattr(llm_config.get_settings(), "deepseek_api_key", "test-key")
    monkeypatch.setattr(llm_config.get_settings(), "deepseek_extra_body", '{"foo":1,"thinking":{}}')
    for raw in (None, "", "legacy"):
        if raw == "":
            monkeypatch.setattr(llm_config.get_settings(), "deepseek_extra_body", "")
        if raw == "legacy":
            monkeypatch.setattr(llm_config, "_db_value", lambda: dict(provider="deepseek", translate_model="old",
                                                                       analysis_model="old-pro"))
        cfg = llm_config.current()
        with translation_service.client_factory() as c:
            translator.translate("水泵", [], client=c)
        analysis.call_model([], feature="analysis", parse=json.loads)
        assert rec.reqs[-2].extensions["timeout"]["read"] == llm_config.get_settings().translate_timeout
        t, a = [json.loads(r.content) for r in rec.reqs[-2:]]
        assert (t["model"], a["model"]) == (cfg.translate_model, cfg.analysis_model)
        assert "foo" not in a and ("foo" in t) == (raw is None)
        if raw == "":
            assert "thinking" not in t and "thinking" not in a
        else:
            assert t["thinking"] == {"type": "disabled"} and a["thinking"] == {"type": "enabled"}


def test_replace_host_and_audit(client, admin_h, leader_h):
    for method, path in [("PUT", URL), ("DELETE", URL), ("POST", URL + "/test"), ("POST", URL + "/models")]:
        assert client.request(method, path, headers=leader_h, json=DS).status_code == 403
    for bad in [{"typo": {"thinking": True}}, {"drawing": {"model": "a" * 101, "thinking": False}}]:
        for send, path in [(client.put, URL), (client.post, URL + "/test")]:
            assert send(path, headers=admin_h, json=DS | {"features": bad}).status_code == 422

    def save(body):
        r = client.put(URL, headers=admin_h, json=body)
        assert r.is_success, r.text
        return {f["key"]: f for f in r.json()["features"]}

    save(DS | {"features": {"drawing": dict(model="  custom  ", thinking=True)}})
    assert save(DS)["drawing"]["model"] == "custom"
    features = {"analysis": dict(model="a", thinking=False)}
    out = save(DS | {"features": features})
    assert not out["drawing"]["model"] and not out["drawing"]["thinking"]
    with SessionLocal() as db:
        assert db.get(AppSetting, "llm").value["features"] == features
        log = db.scalar(select(AuditLog).where(AuditLog.entity_id == "llm").order_by(AuditLog.id.desc()))
        assert json.loads(log.old_value)["features"]["drawing"]["model"] == "custom"
        assert json.loads(log.new_value)["features"] == features
        assert DS["api_key"] not in log.new_value + log.old_value
    out = save(OTHER | {"api_key": "another-key", "analysis_model": ""})
    assert out["analysis"] == dict(key="analysis", model="", thinking=False, default_thinking=True,
                                   default_model="qwen-max")
    assert save(OTHER | {"features": {}})["analysis"]["thinking"]


@pytest.mark.parametrize("key", KEYS)
def test_feature_requests(client, admin_h, rec, key):
    enabled = key in KEYS[:4]
    model = "custom-" + key
    body = DS | {"features": {key: dict(model=model, thinking=enabled)}}
    assert client.put(URL, headers=admin_h, json=body).is_success
    if key in ("translate", "drawing"):
        row = dict(id=0, full="Pump", source_lang="zh", sr="Pumpa", en="Pump")
        with translation_service.client_factory() as c:
            if key == "translate":
                assert client.get("/api/translation/status", headers=admin_h).json()["model"] == model
                translator.translate("水泵", [], client=c)
                rec.messages.append(dict(content=json.dumps(dict(items=[row]))))
                translator.translate_phrases(["水泵"], [], client=c)
            else:
                rec.messages.append(dict(content=json.dumps(dict(items=[row]))))
                translator.translate_labels([("水泵", "")], "en", [], client=c)
    elif key == "assistant":
        tool = dict(id="1", type="function", function=dict(name="unknown", arguments="{}"))
        rec.messages = [dict(content=None, reasoning_content="  原样\n", tool_calls=[tool]), dict(content="ok")]
        assert client.post("/api/assistant/ask", headers=admin_h, json={"question": "test"}).is_success
        assert json.loads(rec.reqs[1].content)["messages"][-2]["reasoning_content"] == "  原样\n"
    elif key == "import":
        rec.messages = [dict(content='{"title":"泵","kind":"manual","targets":[]}')]
        document_reviews._suggest("a.pdf", "", {}, {}, "")
    elif key == "exam_suggest":
        exam_suggest.generate([], [])
    elif key == "exam_comments":
        comment = dict(strengths="ok", weaknesses="ok", advice="ok")
        rec.messages = [dict(content=json.dumps(dict.fromkeys(["zh", "sr", "en"], comment)))]
        exam_comments._generate((1, []))
    elif key == "wincc_report":
        rec.messages = [dict(content='{"summary":"平稳"}')]
        ai.summarize({}, {}, "zh")
    else:
        analysis.call_model([], feature=key, parse=json.loads)
    assert rec.reqs
    for request in rec.reqs:
        sent = json.loads(request.content)
        assert sent["model"] == model
        assert sent["thinking"] == {"type": "enabled" if enabled else "disabled"}
        if enabled:
            assert request.extensions["timeout"]["read"] >= 120


@pytest.mark.parametrize("failed", ["example", "fast", "pro"])
def test_checks(client, admin_h, rec, failed):
    rec.fail_model = failed
    rec.barrier = Barrier(4)
    body = DS | {"features": {"translate": dict(model="example", thinking=True),
                              "assistant": dict(model="fast", thinking=True)}}
    out = client.post(URL + "/test", headers=admin_h, json=body).json()
    assert not out["ok"] and out["model"] == "example" and DS["api_key"] not in json.dumps(out)
    assert bool(out["error"]) == (failed == "example")
    assert bool(out["en"]) == (failed != "example")
    assert len(rec.reqs) == len(out["checks"]) == 4
    assert [(c["model"], c["thinking"], c["features"]) for c in out["checks"]] == [
        ("example", True, ["translate"]), ("fast", False, ["drawing", "import"]),
        ("fast", True, ["assistant"]), ("pro", True, KEYS[4:])]
    for check in out["checks"]:
        assert check["ok"] == (check["model"] != failed)
    for req in rec.reqs:
        sent = json.loads(req.content)
        assert req.extensions["timeout"]["read"] == 60
        assert sent["response_format"] == {"type": "json_object"}
        assert "json" in str(sent["messages"]).lower()


def test_checks_no_key_or_thinking(client, admin_h, rec):
    out = client.post(URL + "/test", headers=admin_h, json=DS | {"api_key": ""}).json()
    assert not rec.reqs and not out["ok"] and out["error"]
    out = client.post(URL + "/test", headers=admin_h, json=OTHER | {"api_key": "test-key"}).json()
    assert len(rec.reqs) == 1 and "thinking" not in json.loads(rec.reqs[0].content)
    assert out["checks"][0]["features"] == KEYS and not out["checks"][0]["thinking"]


def test_empty_analysis_model(client, admin_h, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(llm_config, "_db_value", lambda: dict(provider="deepseek", translate_model="fast",
                                                            analysis_model=""))
        assert llm_config.current().use("analysis")[0] == "deepseek-v4-pro"
    saved = client.put(URL, headers=admin_h, json=DS | {"analysis_model": ""}).json()
    assert all(row["default_model"] == "fast" for row in saved["features"])


def test_candidate_follows_saved_overrides(client, admin_h, rec):
    overrides = dict(translate=dict(model="custom", thinking=True))
    assert client.put(URL, headers=admin_h, json=DS | {"features": overrides}).is_success
    same = client.post(URL + "/test", headers=admin_h, json=DS).json()
    assert same["model"] == "custom" and same["checks"][0]["thinking"]
    changed = client.post(URL + "/test", headers=admin_h, json=DS | {"base_url": "https://new.example.com"}).json()
    assert changed["model"] == "fast" and changed["checks"][0]["thinking"]
    assert llm_config.current().features == overrides


@pytest.mark.parametrize("path", ["translate", "analysis", "assistant", "models", "test"])
def test_redact_before_truncation(client, admin_h, monkeypatch, path):
    def echo(request):
        limit = 300 if path in ("translate", "analysis", "test") else 200
        return httpx.Response(401, text="x" * (limit - 15) + request.headers["authorization"])

    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(echo)))
    assert client.put(URL, headers=admin_h, json=DS).is_success
    if path == "assistant":
        error = client.post("/api/assistant/ask", headers=admin_h, json={"question": "test"}).json()["detail"]
    elif path in ("models", "test"):
        response = client.post(URL + "/" + path, headers=admin_h, json=DS)
        error = response.json()["detail" if path == "models" else "error"]
    else:
        with pytest.raises((translator.TranslationError, analysis.AnalysisError)) as err:
            if path == "translate":
                translation_service.translate_text("回显")
            else:
                analysis.call_model([], feature="analysis")
        error = str(err.value)
    assert "401" in error and "sk-local" not in error


@pytest.mark.parametrize("base", ["http://api.deepseek.com", "https://api.deepseek.com:8443"])
def test_key_origin(client, admin_h, rec, monkeypatch, base):
    monkeypatch.setattr(llm_config.get_settings(), "deepseek_api_key", DS["api_key"])
    body = DS | {"api_key": None, "base_url": base}
    for method, path in [(client.put, ""), (client.post, "/models"), (client.post, "/test")]:
        response = method(URL + path, headers=admin_h, json=body)
        assert response.status_code == 400
        assert response.json()["detail"] == "api_key required when changing the API host"
    assert not rec.reqs
    same = body | {"base_url": "https://API.deepseek.com:443/v1"}
    assert client.put(URL, headers=admin_h, json=same).json()["api_key_set"]
    assert client.put(URL, headers=admin_h, json=body | {"api_key": ""}).is_success
    assert not llm_config.current().api_key


def test_save_after_key_rotation(client, admin_h):
    assert client.put(URL, headers=admin_h, json=DS).is_success
    with SessionLocal() as editor:
        stale = editor.get(AppSetting, "llm")
        assert client.put(URL, headers=admin_h, json=DS | {"api_key": "rotated"}).is_success
        llm_config.save(editor, **(DS | {"api_key": None, "base_url": "", "translate_model": "new"}))
        assert editor.get_bind().dialect.name != "sqlite" or editor.connection().connection.driver_connection.in_transaction
        editor.commit()
        assert stale.value["translate_model"] == "new"
    llm_config.invalidate()
    assert llm_config.current().api_key == "rotated"


def test_invalid_usage_and_isolated_checks(client, admin_h, monkeypatch):
    def respond(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}], "usage": ["oops"]})

    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(respond)))
    assert client.put(URL, headers=admin_h, json=DS).is_success
    assert analysis.call_model([], parse=json.loads, feature="analysis")[1] == {}

    def bad_sample(*args, **kwargs):
        raise AttributeError("bad response " + DS["api_key"])

    monkeypatch.setattr(translator, "translate", bad_sample)
    out = client.post(URL + "/test", headers=admin_h, json=DS).json()
    assert [check["ok"] for check in out["checks"]] == [False, True]
    assert not out["ok"] and DS["api_key"] not in json.dumps(out)


def test_name_translation_budget(client, admin_h, monkeypatch):
    body = DS | {"features": {"translate": {"thinking": True}}}
    assert client.put(URL, headers=admin_h, json=body).is_success
    timeouts = []

    def slow(request):
        timeouts.append(request.extensions["timeout"]["read"])
        raise httpx.ReadTimeout("timeout")

    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(slow)))
    monkeypatch.setattr(translator.time, "sleep", lambda _: None)
    names = translation_service.fill_names({"zh": "等待译名"})
    assert names["en"] == "等待译名" and 0 < sum(timeouts) <= 130


def test_assistant_total_budget(client, admin_h, monkeypatch):
    from types import SimpleNamespace
    from app import assistant

    body = DS | {"features": {"assistant": {"thinking": True}}}
    assert client.put(URL, headers=admin_h, json=body).is_success
    clock = [0]
    timeouts = []

    def advance(seconds):
        clock[0] += seconds

    def slow(request):
        timeout = request.extensions["timeout"]["read"]
        timeouts.append(timeout)
        advance(timeout)
        if len(timeouts) != 2:
            raise httpx.ReadTimeout("timeout")
        call = dict(id="1", function=dict(name="unknown", arguments="{}"))
        return httpx.Response(200, json={"choices": [{"message": {"tool_calls": [call]}}]})

    monkeypatch.setattr(assistant, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=advance))
    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(slow)))
    response = client.post("/api/assistant/ask", headers=admin_h, json={"question": "test"})
    assert response.status_code == 502 and timeouts == [120, 120, 38] and clock[0] == 280
    assert "timeout" in response.json()["detail"]


@pytest.fixture(autouse=True)
def _external_qa(monkeypatch):
    """这里测的是问答本身：当作系统管理员已打开「发给外部服务」（开关本身在 test_outbound.py 测）。"""
    from app import outbound

    monkeypatch.setattr(outbound, "external_qa_allowed", lambda db: True)
