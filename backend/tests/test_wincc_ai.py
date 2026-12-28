"""AI 总结：名称、位号绝不外发；AI 写的数字、编的代号不用；AI 失败报表照发。"""

import json
from types import SimpleNamespace

import pytest

from app import analysis, feishu
from app.db import SessionLocal
from app.models import AuditLog, WinccEvent, WinccPoint, WinccReport, WinccScreen
from app.wincc import ai, reports

T = 1798300800  # 整点
SECRET = ["机密一号球磨机电流", "TajniMlin", "SecretMill", "PLC7_SECRET_MILL_I", "别名机密", "机密报表", "机密单位"]


def point(**k):
    return SimpleNamespace(**dict(name_zh="", name_sr="", name_en="", alias="", item_id="", unit="", kind="number") | k)


@pytest.mark.parametrize(
    "p,shape,want",
    [
        (point(name_zh="2# 泵池液位", unit="m"), None, ("泵池", "液位", "m")),
        (point(name_zh="渣浆泵电流", unit="a"), None, ("泵", "电流", "A")),
        (point(item_id="DEMO_SAG_POWER", unit="KW"), None, ("半自磨机", "功率", "kW")),
        (point(name_sr="Kuglični mlin 1 radi", kind="bool"), None, ("球磨机", "运行信号", "")),
        (point(name_zh="1# 振动筛运行", kind="bool"), None, ("振动筛", "运行信号", "")),
        (point(item_id="DB1.X0"), "cyclone", ("旋流器", "数值", "")),
        (point(item_id="DB1.X0", unit="机密单位"), "text", ("设备", "数值", "")),
    ],
)
def test_only_vocabulary(p, shape, want):
    device, quantity, unit = ai.describe(p, shape)
    assert (device[0], quantity[0], unit) == want


@pytest.fixture
def report(client, monkeypatch):
    with SessionLocal() as db:
        p = WinccPoint(
            source="Q", item_id=SECRET[3], alias=SECRET[4], unit=SECRET[6], kind="number", hi=5,
            name_zh=SECRET[0], name_sr=SECRET[1], name_en=SECRET[2],
        )  # fmt: skip
        db.add(p)
        db.flush()
        rep = WinccReport(name=SECRET[5], kind="daily", lang="zh", time="07:30", point_ids=[p.id], ai=True)
        screen = WinccScreen(
            name_zh=SECRET[5], name_sr="", name_en="", data={"items": [{"type": "pump", "bind": {"run": p.id}}]}
        )
        event = WinccEvent(kind="hi", source="Q", point_id=p.id, value=6, limit=5, at=T * 1000)
        db.add_all([rep, screen, event])
        db.commit()

        # 原脱敏、失败回退和试写测试需要一个有足够有效样本的窗口。
        def samples(ids, start, end):
            yield (
                SimpleNamespace(
                    pid=p.id,
                    _mapping={"t": start},
                    starts=0,
                    head=1,
                    tail=1,
                    n=end - start,
                    bad=0,
                    avg=1,
                    min=1,
                    max=1,
                    last=1,
                ),
                end - start,
            )

        monkeypatch.setattr(reports, "_rows", samples)
        yield db, rep
        for row in (rep, screen, event, p):
            db.delete(row)
        db.commit()


def test_payload_hides_names(report):
    db, rep = report
    for lang in ("zh", "sr", "en"):
        rep.lang = lang
        content, names = reports.ai_input(db, rep, reports.preview(db, rep, (T, T + 3600, SECRET[5])))
        text = json.dumps(content, ensure_ascii=False) + ai.SYSTEM
        assert not [s for s in SECRET if s in text]
        assert content["points"][0]["code"] == "P1" and content["points"][0]["times_over_limit"] == 1
        assert names["P1"] in SECRET
    assert content["points"][0]["device"] == "ball mill"


def test_answer_is_checked():
    parse = ai._parse({"P1": "一号磨"}, "zh")
    got = parse(
        json.dumps({"summary": "[P1] 平稳", "items": ["[P1] 升到 99", "[P2] 异常", "P1 异常", "[P1] 可能堵塞", 3]})
    )
    assert got == {"summary": "「一号磨」 平稳", "items": ["「一号磨」 可能堵塞"]}
    for bad in ({"summary": "升到 9"}, {"summary": "", "items": []}, {"items": ["好"]}):
        with pytest.raises((ValueError, KeyError)):
            parse(json.dumps(bad))


@pytest.mark.parametrize("ok", [True, False])
def test_send(report, monkeypatch, ok):
    db, rep = report
    posted = []

    def model(messages, parse, attempts, feature):
        assert feature == "wincc_report"
        if not ok:
            raise analysis.AnalysisError("x")
        return parse('{"summary": "[P1] 平稳"}'), {}, "m"

    monkeypatch.setattr(analysis, "call_model", model)
    monkeypatch.setattr(feishu, "config", lambda db: ("DEMO", None))
    monkeypatch.setattr(feishu, "post_message", lambda *a: posted.append(json.dumps(a[-1], ensure_ascii=False)))
    assert reports.send(db, rep, None, (T, T + 3600, "")) == "sent"
    assert SECRET[0] in posted[0] and (ai.TITLE["zh"] in posted[0]) == ok and (ai.FAILED["zh"] in posted[0]) != ok
    row = (
        db.query(AuditLog).filter_by(entity="wincc_report", entity_id=str(rep.id)).order_by(AuditLog.id.desc()).first()
    )
    assert json.loads(row.new_value)["ai"] is ok


def test_try_out(client, admin_h, report, monkeypatch):
    rep = report[1]
    url = f"/api/wincc/reports/{rep.id}/ai"
    monkeypatch.setattr("app.routers.wincc.llm_config.current", lambda: SimpleNamespace(configured=False))
    assert client.post(url, headers=admin_h).status_code == 400
    monkeypatch.setattr("app.routers.wincc.llm_config.current", lambda: SimpleNamespace(configured=True))
    monkeypatch.setattr(analysis, "call_model", lambda m, parse, attempts, feature: (parse('{"summary": "平稳"}'), {}, "m"))
    got = client.post(url, headers=admin_h).json()
    assert got["summary"] == "平稳" and not [s for s in SECRET if s in json.dumps(got["sent"], ensure_ascii=False)]
    assert client.post(url).status_code == 401


def test_all_skipped(client, admin_h, report, monkeypatch):
    db, rep = report
    monkeypatch.setattr(reports, "_rows", lambda *args: [])
    monkeypatch.setattr("app.routers.wincc.llm_config.current", lambda: SimpleNamespace(configured=True))
    monkeypatch.setattr(analysis, "call_model", lambda *a, **kw: pytest.fail("unexpected AI call"))
    posted = []
    monkeypatch.setattr(feishu, "config", lambda db: ("DEMO", None))
    monkeypatch.setattr(feishu, "post_message", lambda *a: posted.append(str(a[-1])))
    assert reports.send(db, rep, None, (T, T + 60, "")) == "sent"
    assert "跳过 1 个测点" in posted[0] and "缺测" in posted[0]
    got = client.post(f"/api/wincc/reports/{rep.id}/ai", headers=admin_h).json()
    assert got["skipped"] == 1 and got["sent"] is None
