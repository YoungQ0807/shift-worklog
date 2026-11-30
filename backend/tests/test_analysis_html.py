import json
import re

import pytest

from app.analysis import parse_report
from app.analysis_html import render_html


@pytest.mark.parametrize("text", ["bad JSON", "[]", "{}", '{"summary": 1}', '{"summary": "   "}'])
def test_parse_rejects_invalid_summary(text):
    with pytest.raises(ValueError):
        parse_report(text)


def test_parse_filters_invalid_items_and_caps_lengths():
    parsed = parse_report(json.dumps({
        "summary": "  " + "x" * 700 + "  ",
        "unknown": 1,
        "points": [{"level": {}, "text": "invalid"}, {"level": "fine", "text": "invalid"},
                   {"level": "good", "text": 5}, None] +
                  [{"level": " good ", "text": " OK ", "ignore": True}] * 8,
        "attention": {"kind": "person"},
        "recommendations": [{"priority": "urgent", "text": "skip"}, {"priority": "low", "text": " retain "}],
        "limitations": [1, "", " "] + [" acceptable "] * 8,
    }))
    assert parsed == {
        "summary": "x" * 600,
        "points": [{"level": "good", "text": "OK"}] * 6,
        "attention": [],
        "recommendations": [{"priority": "low", "text": "retain"}],
        "limitations": ["acceptable"] * 4,
    }


def test_render_escapes_model_text_and_names():
    unsafe = '<script>alert("test")</script>'
    report = parse_report(json.dumps({
        "summary": unsafe,
        "points": [{"level": "good", "text": unsafe}],
        "attention": [{"kind": "person", "who": unsafe, "reason": unsafe}],
        "recommendations": [{"priority": "low", "text": "Low priority"}, {"priority": "high", "text": "High priority"}],
        "limitations": [unsafe],
    }))
    stats = {
        "period": {"start": "2026-11-30", "end": "2026-11-30"},
        "daily": [{"date": "2026-11-30", "tasks": 3, "done": 1, "task_hours": 4.5, "overtime_hours": 2}],
        "people": [{"name": unsafe, "team": unsafe, "tasks": 1, "task_hours": 4.5}],
        "teams": [{"team": unsafe, "tasks": 3, "by_status": {"done": 1, "discarded": 1, "handed_over": 0,
                                                            "not_started": 1, "in_progress": 0},
                   "open_overdue": 1, "tasks_per_member": None, "members_present_but_no_tasks": [unsafe]}],
        "kinds": {"fault": 3, "maintenance": 0, "inspection": 0, "other": 0},
        "totals": {"tasks": 3},
    }
    result = render_html(report, stats, "en", team_name=unsafe, department_name=unsafe)
    assert "<script" not in result and "http://" not in result and "https://" not in result
    assert result.count("&lt;script&gt;") >= 10
    assert "<svg" in result and "<table" in result
    assert re.findall(r'<section data-section="([^"]+)"', result) == [
        "kpi", "daily_chart", "people_chart", "team_chart", "kind_chart", "ai_points",
        "attention", "recommendations", "limitations", "people_table", "team_table",
    ]
    assert "50.0%" in result and "100.0%" in result
    assert result.index("High priority") < result.index("Low priority")
    assert 'lang="sr-Latn"' in render_html(report, stats, "sr")
    assert "故障维修" in render_html(report, stats, "zh")


def test_render_only_selected_sections_in_order():
    report = parse_report('{"summary":"Included summary","limitations":["Included limitation"]}')
    stats = {"period": {"start": "2026-11-30", "end": "2026-11-30"}}
    result = render_html(report, stats, "en", sections=["limitations", "unknown", "ai_points"])
    assert re.findall(r'<section data-section="([^"]+)"', result) == ["limitations", "ai_points"]
    assert result.index("Included limitation") < result.index("Included summary")
    assert "<svg" not in result and "<table" not in result
    for sections in ([], ["unknown"]):
        empty = render_html({}, stats, "en", sections=sections)
        assert "<section data-section=" not in empty
        assert "<h1>AI workload analysis</h1>" in empty and "<footer>" in empty
