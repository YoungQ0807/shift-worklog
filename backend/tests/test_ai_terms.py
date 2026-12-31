import json

import pytest

from app import ai_terms, analysis, experience, report_schedule
from app.db import SessionLocal
from app.models import AiReport
from app.wincc import ai
from .test_analysis import START, END, data, llm  # noqa: F401


@pytest.mark.parametrize("lang", ["zh", "sr", "en"])
def test_terms(lang):
    text = """`people.open_overdue` "not_started" 'in_progress' handed_over tasks_without_workers teams.by_status.done"""
    result = ai_terms.clean(text, lang)
    assert not any(c in result for c in "_`'\".")
    assert analysis.LABELS[lang]["open_overdue"] in result
    assert analysis.LABELS[lang]["done"] in result
    assert ai_terms.clean(result, lang) == result
    keep = "M_open_overdue_1 M-open_overdue PLC.in_progress open_overdue.csv /open_overdue A1 [#123] [P1] " \
           "https://example.invalid/?x=open_overdue&status=done done open kind normal other_unrecognized"
    assert ai_terms.clean(keep, lang) == keep
    assert "open_overdue" in ai_terms.rule(lang)
    assert "open_overdue" not in ai_terms.rule(lang, "wincc")


def test_explicit_forms():
    assert ai_terms.clean("未完成且超期（`open_overdue`）", "zh") == "未完成且超期"
    assert ai_terms.clean("`done` status=done kind=fault", "zh") == "已完成 状态为已完成 类型为故障维修"
    assert ai_terms.clean("`done`", "sr") == "Završeno"
    assert ai_terms.clean("`done`", "en") == "`done`"
    assert ai_terms.answer("`status` in_progress", "zh", [{"name": "network_device"}]) == "`status` in_progress"
    assert ai_terms.answer("in_progress", "zh", []) == "进行中"


def test_report(client, admin_h, llm, data):
    llm.reply = lambda _: json.dumps({"summary": "people.open_overdue", "limitations": ["not_started"],
                                      "points": [{"level": "good", "text": "handed_over"}]})
    r = client.post("/api/analysis", headers=admin_h, json={"start": START, "end": END, "team_id": data["team"]})
    assert r.status_code == 201 and len(llm.bodies) == 1
    rid = r.json()["id"]
    with SessionLocal.begin() as db:
        rep = db.get(AiReport, rid)
        assert rep.report_json["summary"] == "未完成且超期"
        assert rep.report_json["points"] == [{"level": "good", "text": "已移交"}]
        assert "未开始" in rep.report_md
        assert "open_overdue" in rep.stats["teams"][0]
        rep.report_json = rep.report_json | {"summary": "tasks_without_workers"}
        rep.report_md = "tasks_without_workers"
        assert "未分配人员的任务" in str(report_schedule.message(db, rep))
    for suffix in ("", "/html", "/html?download=true"):
        r = client.get(f"/api/analysis/{rid}{suffix}", headers=admin_h)
        assert r.is_success and "未分配人员的任务" in r.text
    with SessionLocal() as db:
        rep = db.get(AiReport, rid)
        assert rep.report_json["summary"] == rep.report_md == "tasks_without_workers"


def test_wincc():
    parse = ai._parse({"P1": "PLC_valid_rate_1"}, "zh")
    result = parse(json.dumps({"summary": "[P1] valid_rate", "items": ["[P2] run_hours", "35", "times_over_limit"]}))
    assert result == {"summary": "「PLC_valid_rate_1」 有效数据率", "items": ["超限次数"]}


def test_experience():
    value = dict(zh="`normal`", sr="`normal`", en="normal", refs=[1])
    fields, refs = experience.validate(json.dumps(dict.fromkeys(experience.FIELDS, value)),
                                       {"materials": [{"text": "normal"}]}, ["source"])
    assert all(fields[k]["zh"] == "正常" and refs[k] == ["source"] for k in experience.FIELDS)


def test_old_answers(client, admin_h):
    from sqlalchemy import select
    from app.models import AiQuestion, User

    with SessionLocal.begin() as db:
        uid = db.scalar(select(User.id).where(User.role == "admin"))
        row = AiQuestion(user_id=uid, lang="zh", question="in_progress", answer="in_progress [#123]")
        db.add(row)
        db.flush()
        qid = row.id
    history = client.get("/api/assistant/history", headers=admin_h).json()
    item = next(x for x in history if x["id"] == qid)
    assert item["question"] == "in_progress" and item["answer"] == "进行中 [#123]"
    with SessionLocal() as db:
        assert db.get(AiQuestion, qid).answer == "in_progress [#123]"
