from types import SimpleNamespace

import pytest

from app.wincc import reports
from app.wincc.store import aggregate


@pytest.mark.parametrize(
    "good,bad,arrival,valid,allowed,status",
    [
        (60, 0, 1, 1, True, "ok"),
        (6, 54, 1, 0.1, False, "bad"),
        (6, 0, 0.1, 0.1, False, "missing"),
        (48, 12, 1, 0.8, True, "bad"),
        (47, 13, 1, 47 / 60, False, "bad"),
        (48, 0, 0.8, 0.8, True, "missing"),
        (0, 60, 1, 0, False, "bad"),
        (0, 0, 0, 0, False, "missing"),
        (15, 15, 0.5, 0.25, False, "mixed"),
    ],
)
def test_quality(good, bad, arrival, valid, allowed, status):
    q = reports._quality(60, good, bad)
    assert q["arrival_rate"] == q["completeness"] == arrival
    assert q["valid_rate"] == valid
    assert q["missing_count"] == 60 - good - bad
    assert q["quality_status"] == status and q["analysis_allowed"] is allowed


def test_boundaries():
    q = reports._quality(0, 0, 0)
    assert q["arrival_rate"] is q["valid_rate"] is None and not q["analysis_allowed"]
    assert not reports._quality(10000, 7999, 2001)["analysis_allowed"]
    assert reports._quality(60, 61, 0)["valid_rate"] == 1


def test_mixed_report(monkeypatch):
    points = [
        SimpleNamespace(
            id=i,
            kind="number",
            unit="m",
            name_zh=str(i),
            source="A",
            lo=None,
            hi=None,
            alias="",
            item_id="",
            name_sr="",
            name_en="",
        )
        for i in range(4)
    ]
    db = SimpleNamespace(scalars=lambda query: points, execute=lambda query: SimpleNamespace(all=lambda: []))
    report = SimpleNamespace(point_ids=list(range(4)), lang="zh", name="test", kind="daily")
    monkeypatch.setattr(reports.ai, "_shapes", lambda db: {})

    def rows(name, ids, start, end):
        if start != 0:
            return
        for i, (good, received, value) in enumerate([(60, 60, 1), (6, 60, 2), (6, 6, 3), (60, 60, 0)]):
            stats = aggregate([value] * good + [None] * (60 - good), (1 << received) - 1)
            yield SimpleNamespace(pid=i, _mapping={"t": start}, **stats)

    monkeypatch.setattr(reports, "history", lambda: SimpleNamespace(rows=rows, period_history=lambda: {"A": []}))
    body = reports.preview(db, report, (0, 60, ""))
    data = body["rows"]
    assert [(r["arrival_rate"], r["valid_rate"]) for r in data] == [(1, 1), (1, 0.1), (0.1, 0.1), (1, 1)]
    assert all(data[3][k] == 0 for k in ("avg", "min", "max", "last"))
    for i, lang in enumerate(reports.LANGS):
        for r in data:
            line = reports._line(r, 1, lang)
            assert reports.LABELS["valid"][i] in line and reports.LABELS["arrival"][i] in line
            assert (reports.LABELS["insufficient"][i] in line) == (not r["analysis_allowed"])
    content, names = reports.ai_input(db, report, body)
    assert names == {"P1": "0", "P2": "3"}
    assert len(content["points"]) == 2
    assert all("before" not in item for item in content["points"])


@pytest.mark.parametrize("legacy", [False, True])
def test_mid_minute_period_change(tmp_path, monkeypatch, legacy):
    from app.db import make_engine
    from app.wincc.store import Store

    store = Store(make_engine(f"sqlite:///{tmp_path}/history.db"))
    monkeypatch.setattr(reports, "history", lambda: store)
    point = SimpleNamespace(id=1, source="A", kind="bool", unit="", name_zh="泵")
    db = SimpleNamespace(scalars=lambda query: [point])
    report = SimpleNamespace(point_ids=[1], lang="zh", name="test")
    store.save_period("A", -60, 1)
    store.save_period("A", 25, 10)
    samples = dict.fromkeys(range(25), 1.0) | {1: None, 10: None, 30: 0.0, 40: 1.0}
    # 旧库在变更分钟已按一秒写过分钟和小时汇总，原始秒样本仍在。
    store.merge({0: {1: samples}}, {1: "A"}, {} if legacy else store.period_history())
    for end in (60, 3600):
        row = reports.preview(db, report, (0, end, ""))["rows"][0]
        assert (row["expected_count"], row["received_count"], row["valid_count"], row["bad_count"]) == (
            end // 10, 5, 4, 1)
        assert row["arrival_rate"] == 50 / end and row["valid_rate"] == 40 / end
        assert row["run_hours"] == pytest.approx(30 / 3600) and row["starts"] == 1
    if not legacy:
        sec = next(store.rows("sec", [1], 0, 60))
        assert (sec.got, sec.bad) == (27, 2)
        for name in ("minute", "hour"):
            stats = next(store.rows(name, [1], 0, 60))
            assert (stats.n, stats.bad, stats.avg) == (4, 1, 0.75)
    with store.engine.begin() as conn:
        conn.exec_driver_sql("DELETE FROM sec")
    row = reports.preview(db, report, (0, 60, ""))["rows"][0]
    assert row["received_count"] == (0 if legacy else 5)
    store.engine.dispose()


def test_live_period_change():
    from app.wincc.receiver import Receiver

    live = dict(sample=40000, sample_at=40000, window_start=0)
    mask = (1 << 25) - 1 | 1 << 40
    receiver = SimpleNamespace(live={"A": live}, changes={"A": [(-60, 1), (0, 10)]},
                               counts={"A": {0: mask.bit_count()}}, owners={1: "A"}, seen={0: {1: mask}})
    assert Receiver.completeness(receiver, "A", 40, 1) == 4 / 5
    assert Receiver.completeness(receiver, "A", 59, 1) == 4 / 6
