"""对外发送前的脱敏，和 AI 问答默认不对外。数据都是虚构的。"""
import json

import httpx
import pytest

from app import assistant, llm_config, outbound, translation_service


def _red():
    return outbound.Redactor(["王测试", "Petar Testic"], ["EMP-7788"])


def test_mask_and_restore():
    r = _red()
    text = "王测试 (Wang Ceshi) 和 Petar Testic, EMP-7788, a@b.example, 10.20.30.40, 192.168.7, AA:BB:CC:DD:EE:FF, +381 64 123 4567"
    hidden = r.mask(text)
    for secret in ("王测试", "Wang Ceshi", "Petar", "7788", "a@b", "10.20", "192.168", "AA:BB", "381"):
        assert secret not in hidden
    assert r.restore("NAME_X01 / IP_X01") == "王测试 / 10.20.30.40"
    assert json.loads(r.restore('{"zh":"NAME_X01","sr":"NAME_X01"}')) == {"zh": "王测试", "sr": "Wang Ceshi"}
    assert r.mask("球磨机 3# 轴承 75℃，功率 1.5 kW") == "球磨机 3# 轴承 75℃，功率 1.5 kW"


def test_hard_cases():
    r = outbound.Redactor(["Petar Testic", "tuser_one", "李测"], ["EMP-7788", "12"])
    hidden = r.mask("PETAR TESTIC在修, petar testic; tuser_one; 电话13812345678; MAC:AA:BB:CC:DD:EE:FF; 工号12; 工号EMP-7788。 "
                    "addr:fe80::1 2001:db8:0:0:0:0:2:1 ::ffff:10.1.2.3")
    for secret in ("PETAR", "petar", "tuser_one", "138123", "AA:BB", "工号12", "7788", "fe80", "2001:db8", "10.1.2.3"):
        assert secret not in hidden
    for text in ('employee_no: 12', '{"employee_no": "12"}', '{"employee_no": 12}', "radni broj 12"):
        assert "12" not in r.mask(text)
    assert r.mask("10:30:00 开机, 12 台泵, std::foo") == "10:30:00 开机, 12 台泵, std::foo"


def test_names_from_database_include_accounts(client, admin_h):
    names, _ = outbound._people()
    assert "t3_leader1" in names and "admin" not in names


@pytest.mark.parametrize("url,local", [
    ("https://api.deepseek.com/v1", False), ("http://192.168.1.9:11434/v1", True), ("http://localhost:8000", True),
    ("http://[::1]:8000/v1", True), ("http://llm-server/v1", False), ("http://ai.local/v1", False), ("https://8.8.8.8/v1", False),
])
def test_local_addresses(url, local):
    assert outbound.is_local(url) is local


def test_every_round_is_masked(monkeypatch):
    """第二轮带着查询结果和上一轮的调用参数，也不能有真值；回来的参数换回原文。"""
    monkeypatch.setattr(outbound, "redactor", lambda url: _red())
    sent = []

    def handler(request):
        sent.append(request.content.decode())
        call = {"id": "c1", "function": {"name": "worker_work", "arguments": '{"worker":"NAME_X01"}'}}
        return httpx.Response(200, json={"choices": [{"message": {"content": "", "tool_calls": [call]}}]})

    cfg = llm_config.env_default()
    body = {"messages": [{"role": "system", "content": "s"}, {"role": "user", "content": "王测试在干什么"}]}
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        reply = assistant._post(client, cfg, body)
        msg = reply["choices"][0]["message"]
        assert json.loads(msg["tool_calls"][0]["function"]["arguments"]) == {"worker": "王测试"}
        body["messages"] += [{"role": "assistant", "content": "", "tool_calls": msg["tool_calls"]},
                             {"role": "tool", "tool_call_id": "c1", "content": '{"worker":"王测试","ip":"10.1.2.3"}'}]
        assistant._post(client, cfg, body)
    assert len(sent) == 2 and not any(s in one for one in sent for s in ("王测试", "10.1.2.3"))
    assert body["messages"][-1]["content"].endswith('"10.1.2.3"}')  # 原来的对话不改


def test_equipment_and_network_names():
    r = outbound.Redactor([], [], ["PU-101", "核心交换机1#"])
    hidden = r.mask("PU-101 漏油，核心交换机1#掉线；PU-1012 正常")
    assert hidden == "TAG_X01 漏油，TAG_X02掉线；PU-1012 正常"
    assert r.restore(hidden) == "PU-101 漏油，核心交换机1#掉线；PU-1012 正常"
    lower = r.mask("pu-101 又漏了")
    assert "pu-101" not in lower and r.restore(lower) == "pu-101 又漏了"


def test_one_letter_and_two_digit_tags():
    r = outbound.Redactor([], [], ["12", "A"])
    text = '{"equipment": "12 球磨机", "device": "A"} 位号12，设备名：A'
    hidden = r.mask(text)
    assert "12" not in hidden and '"A"' not in hidden and "：A" not in hidden
    assert r.restore(hidden.split("} ")[1]) == "位号12，设备名：A"
    assert r.mask("12 台泵，A 班") == "12 台泵，A 班"


def test_several_devices_in_one_line():
    r = outbound.Redactor([], [], ["12", "A"])
    joined = json.dumps({"equipment": "; ".join(f"{outbound.tag(c)} 泵" for c in ("12", "A", "PU-101"))}, ensure_ascii=False)
    hidden = r.mask(joined)
    assert "12" not in hidden and "A 泵" not in hidden and r.restore(hidden) == joined
    assert outbound.tag("PU-101") == "PU-101"


def test_short_tags_and_plain_device_names(client):
    from app.db import SessionLocal
    from app.models import TopologyLedger

    with SessionLocal() as db:
        assert db.get(TopologyLedger, 1) is None
        db.add(TopologyLedger(id=1, version=1, data={"devices": [{"设备名": "测试核心交换机"}, {"设备名": "Q7"}, {"设备名": "12"}]}))
        db.commit()
    try:
        asking, translating = outbound._things(False), outbound._things(True)
        assert {"测试核心交换机", "Q7", "12"} <= set(asking)
        assert "Q7" in translating and "测试核心交换机" not in translating
    finally:
        with SessionLocal() as db:
            db.delete(db.get(TopologyLedger, 1))
            db.commit()


def test_external_qa_is_open_by_default_and_can_be_closed(client, admin_h, monkeypatch):
    calls = []
    monkeypatch.setattr(translation_service, "client_factory",
                        lambda: httpx.Client(transport=httpx.MockTransport(lambda r: calls.append(r) or httpx.Response(500))))
    url = "/api/settings/llm/external-qa"
    assert client.get("/api/settings/llm", headers=admin_h).json()["external_qa"] is True
    out = client.put(url, headers=admin_h, json={"allowed": False}).json()
    assert out["external_qa"] is False and out["local"] is False
    r = client.post("/api/assistant/ask", headers=admin_h, json={"question": "x", "company": True})
    assert r.status_code == 403 and not calls
    client.put(url, headers=admin_h, json={"allowed": True})
