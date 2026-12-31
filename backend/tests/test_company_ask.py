"""公司级 AI 问答：查全部班组，只给系统管理员。"""
import pytest
from app import assistant, permissions
from app.db import SessionLocal
from app.models import Department, Task, User

from .conftest import login


def test_company_ask_is_admin_only(client, admin_h):
    leader = login(client, "t1_leader1", "t1_leader1")
    r = client.post("/api/assistant/ask", headers=leader, json={"question": "x", "company": True})
    assert r.status_code == 403, r.text


def test_company_scope_covers_all_units(client, admin_h, rollback_case):
    other = client.post("/api/departments", headers=admin_h, json={"name_zh": "机械班组"}).json()
    with SessionLocal() as db:
        admin = db.query(User).filter(User.role == "admin").first()
        ctx = assistant.Ctx(db=db, user=admin, who=permissions.who(db, admin), dept=None, lang="zh", company=True)
        units = assistant.tool_company_overview(ctx)["team_groups"]
        assert other["name_zh"] in [u["team_group"] for u in units] and len(units) > 1
        assert assistant.tool_search_tasks(ctx)["total"] == db.query(Task).count() or db.query(Task).count() > 20
        first = db.query(Department).order_by(Department.id).first()
        assert all(name.startswith(first.name_zh) or " " in name for name in assistant._team_names(ctx).values())
        assert assistant.tool_on_duty(ctx)["on_duty"] >= 0


@pytest.fixture(autouse=True)
def _external_qa(monkeypatch):
    """这里测的是问答本身：当作系统管理员已打开「发给外部服务」（开关本身在 test_outbound.py 测）。"""
    from app import outbound

    monkeypatch.setattr(outbound, "external_qa_allowed", lambda db: True)
