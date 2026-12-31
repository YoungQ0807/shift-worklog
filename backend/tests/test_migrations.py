"""数据库迁移测试。默认用 SQLite；设置环境变量 TEST_PG_URL 时同时在 PostgreSQL 上跑。

TEST_PG_URL 指向一个可以随便清空的空库，例如 postgresql+psycopg://postgres@/mig?host=/tmp&port=5433
"""

import os
import shutil
import uuid

import pytest
from alembic import command
from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError

from app import migrate
from app.db import Base, make_engine

EXTRA = '''
"""练习用：给 workers 加两列（一列可空，一列非空带默认值）"""
from alembic import op
import sqlalchemy as sa

revision = "practice"
down_revision = "{head}"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("workers") as b:
        b.add_column(sa.Column("phone", sa.String(30), nullable=True))
        b.add_column(sa.Column("shift_note", sa.String(50), nullable=False, server_default="n/a"))


def downgrade():
    with op.batch_alter_table("workers") as b:
        b.drop_column("shift_note")
        b.drop_column("phone")
'''


def _urls(tmp_path):
    urls = [("sqlite", f"sqlite:///{tmp_path}/m.db")]
    if os.environ.get("TEST_PG_URL"):
        urls.append(("postgresql", os.environ["TEST_PG_URL"]))
    return urls


@pytest.fixture(params=["sqlite", "postgresql"])
def engine(request, tmp_path):
    url = dict(_urls(tmp_path)).get(request.param)
    if url is None:
        pytest.skip("没设置 TEST_PG_URL")
    eng = make_engine(url)
    if request.param == "postgresql":  # 清空
        with eng.begin() as c:
            c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    yield eng
    eng.dispose()


def test_migrations_match_models(engine):
    """从空库执行全部迁移后，结构必须和 app/models.py 完全一致（改了模型忘写迁移会在这里失败）。"""
    migrate.upgrade(engine)
    with engine.connect() as c:
        assert migrate.current_revision(c) == migrate.head_revision()
        assert migrate.schema_diff(c) == []


def test_0083_old_camera_texts_are_private_by_default(engine):
    cfg = migrate.alembic_config()
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0082")
        conn.execute(text(
            "INSERT INTO camera_texts (source, source_lang, translation_status, translation_attempts, updated_at) "
            "VALUES ('张师傅已检查', 'zh', 'pending', 1, CURRENT_TIMESTAMP)"))
        command.upgrade(cfg, "0083")
        assert conn.scalar(text("SELECT count(*) FROM camera_texts WHERE NOT shared")) == 1
        command.downgrade(cfg, "0082")
        assert conn.execute(text("SELECT source, translation_attempts FROM camera_texts")).one() == ("张师傅已检查", 1)


def test_0031_preserves_annual_records_links_and_whole_day_times(engine, monkeypatch):
    """旧年度记录归并月度但不删行，跨夏令时的整日期间按工厂时区回填。"""
    import json
    from datetime import datetime, timezone

    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "app_timezone", "Europe/Belgrade")
    cfg = migrate.alembic_config()
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "0030")
        _seed(connection)
        connection.execute(text(
            "INSERT INTO maintenance_windows (id, department_id, kind, start_date, end_date, created_by, "
            "updated_by, created_at, updated_at) VALUES "
            "(7, 1, 'annual', '2027-03-27', '2027-03-28', 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"))
        connection.execute(text(
            "INSERT INTO work_plans (id, department_id, mode, starts_at, due_at, maintenance_window_id) VALUES "
            "(9, 1, 'annual', '2027-03-26 23:00:00+00:00', '2027-03-28 22:00:00+00:00', 7)"))
        connection.execute(text(
            "INSERT INTO projects (id, name_zh, source_lang, translation_status, team_id, work_plan_id, created_by, "
            "updated_by, created_at, updated_at) VALUES "
            "(1, '旧年度检修', 'zh', 'done', 1, 9, 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"))
        connection.execute(text("UPDATE tasks SET work_plan_id=9, project_id=1 WHERE id=1"))
    migrate.upgrade(engine)

    def instant(value):
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value)
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)

    with engine.connect() as connection:
        assert migrate.current_revision(connection) == migrate.head_revision()
        assert migrate.schema_diff(connection) == []
        window = connection.execute(text("SELECT kind, starts_at, ends_at FROM maintenance_windows WHERE id=7")).one()
        assert window.kind == "monthly"
        assert instant(window.starts_at) == datetime(2027, 3, 26, 23, tzinfo=timezone.utc)
        assert instant(window.ends_at) == datetime(2027, 3, 28, 22, tzinfo=timezone.utc)
        plan = connection.execute(text("SELECT mode, maintenance_window_id, starts_at, due_at FROM work_plans WHERE id=9")).one()
        assert plan.mode == "monthly" and plan.maintenance_window_id == 7
        assert instant(plan.starts_at) == instant(window.starts_at)
        assert instant(plan.due_at) == instant(window.ends_at)
        assert connection.execute(text("SELECT work_plan_id, project_id FROM tasks WHERE id=1")).one() == (9, 1)
        assert connection.execute(text("SELECT work_plan_id FROM projects WHERE id=1")).scalar() == 9
        log = connection.execute(text("SELECT new_value FROM audit_log WHERE entity='system' AND entity_id='0031'")).scalar()
        assert json.loads(log) == {"mode": "monthly", "records_preserved": True, "bound_waiting_plans": 0}


def test_0031_binds_only_unassigned_work_to_the_nearest_live_window_in_its_department(engine):
    import json
    from datetime import datetime, timedelta, timezone

    day = datetime.now(timezone.utc).date() + timedelta(days=30)
    cfg = migrate.alembic_config()
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "0030")
        _seed(connection)
        connection.execute(text(
            "INSERT INTO departments (id, code, name_zh, name_sr, name_en, sort_order, is_active, created_at) "
            "VALUES (2, 'OTHER', '其他车间', 'Drugi pogon', 'Other workshop', 1, true, CURRENT_TIMESTAMP)"))
        for wid, dept, kind, start in (
            (6, 1, "monthly", day - timedelta(days=60)),
            (7, 1, "monthly", day),
            (8, 1, "annual", day + timedelta(days=7)),
            (9, 2, "monthly", day - timedelta(days=1)),
        ):
            connection.execute(text(
                "INSERT INTO maintenance_windows (id, department_id, kind, start_date, end_date, created_by, "
                "updated_by, created_at, updated_at) VALUES "
                "(:id, :dept, :kind, :start, :end, 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"),
                {"id": wid, "dept": dept, "kind": kind, "start": start.isoformat(), "end": (start + timedelta(days=1)).isoformat()})
        for pid, mode, window in ((1, "annual", None), (2, "monthly", None), (3, "duration", None),
                                  (4, "annual", 8), (5, "annual", None)):
            connection.execute(text(
                "INSERT INTO work_plans (id, department_id, mode, maintenance_window_id, starts_at, due_at) VALUES "
                "(:id, 1, :mode, :window, :start, :end)"),
                {"id": pid, "mode": mode, "window": window,
                 "start": "2027-01-01 09:45:00+00:00" if window or pid == 5 else None,
                 "end": "2027-01-02 10:30:00+00:00" if window or pid == 5 else None})
        connection.execute(text("UPDATE tasks SET work_plan_id=1 WHERE id=1"))
    migrate.upgrade(engine)
    with engine.connect() as connection:
        rows = {row.id: row for row in connection.execute(text(
            "SELECT id, mode, maintenance_window_id, starts_at, due_at FROM work_plans ORDER BY id"))}
        assert set(rows) == {1, 2, 3, 4, 5}
        window = connection.execute(text("SELECT starts_at, ends_at FROM maintenance_windows WHERE id=7")).one()
        for pid in (1, 2):
            assert rows[pid].mode == "monthly" and rows[pid].maintenance_window_id == 7
            assert rows[pid].starts_at == window.starts_at and rows[pid].due_at == window.ends_at
        assert rows[3].mode == "duration" and rows[3].maintenance_window_id is None
        assert rows[4].maintenance_window_id == 8
        assert str(rows[4].starts_at).startswith("2027-01-01 09:45:00")
        assert str(rows[4].due_at).startswith("2027-01-02 10:30:00")
        assert rows[5].mode == "monthly" and rows[5].maintenance_window_id is None
        assert str(rows[5].starts_at).startswith("2027-01-01 09:45:00")
        assert str(rows[5].due_at).startswith("2027-01-02 10:30:00")
        assert connection.execute(text("SELECT work_plan_id FROM tasks WHERE id=1")).scalar() == 1
        log = connection.execute(text("SELECT new_value FROM audit_log WHERE entity='system' AND entity_id='0031'")).scalar()
        assert json.loads(log)["bound_waiting_plans"] == 2


def test_audit_trigger_installed_by_migration(engine):
    migrate.upgrade(engine)
    with engine.connect() as c:
        c.execute(text("INSERT INTO audit_log (at, action, entity, entity_id) VALUES (CURRENT_TIMESTAMP, 'x', 'y', '1')"))
        c.commit()
        with pytest.raises(DBAPIError):
            c.execute(text("UPDATE audit_log SET action = 'z'"))
        c.rollback()


def _seed(c):
    if not c.execute(text("SELECT count(*) FROM departments")).scalar():  # 迁移 0017 会建默认车间；create_all 不会
        c.execute(text("INSERT INTO plants (id, code, name_zh, name_sr, name_en, sort_order) "
                       "VALUES (1, 'concentrator', '选矿厂', 'P', 'P', 0)"))
        c.execute(text("INSERT INTO departments (id, code, name_zh, name_sr, name_en, sort_order, is_active, created_at, plant_id) "
                       "VALUES (1, 'D1', '车间', 'Pogon', 'Workshop', 0, true, CURRENT_TIMESTAMP, 1)"))
    c.execute(text("INSERT INTO teams (id, code, name_zh, name_sr, name_en, kind, pattern, cycle_start, holiday_off, "
                   "is_main, sort_order, department_id) VALUES (1, 'T1', '1班', 'Smena 1', 'Team 1', 'cycle', "
                   "'[\"day\",\"day\",\"middle\",\"middle\",\"night\",\"night\",\"off\",\"off\"]', "
                   "'2026-10-28', false, true, 0, 1)"))
    c.execute(text("INSERT INTO users (id, username, password_hash, full_name, role, team_id, lang, is_active, created_at) "
                   "VALUES (1, 'u', 'h', 'U', 'leader', 1, 'zh', true, CURRENT_TIMESTAMP)"))
    c.execute(text("INSERT INTO workers (id, name, team_id, is_active, created_at) VALUES (1, 'Petar', 1, true, CURRENT_TIMESTAMP)"))
    c.execute(text(
        "INSERT INTO tasks (id, client_id, content_zh, source_lang, translation_status, translation_attempts, manual_fields, "
        "team_id, origin_team_id, status, shift_date, shift_kind, chain_started_at, handover_count, created_by, updated_by, "
        "recorded_at, created_at, updated_at) VALUES (1, :cid, '检查球磨机', 'zh', 'pending', 0, '[]', 1, 1, 'not_started', "
        "'2026-11-21', 'day', CURRENT_TIMESTAMP, 0, 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"),
        {"cid": str(uuid.uuid4())})
    c.execute(text("INSERT INTO task_workers (task_id, worker_id) VALUES (1, 1)"))
    c.execute(text("INSERT INTO audit_log (at, user_id, action, entity, entity_id) VALUES (CURRENT_TIMESTAMP, 1, 'create', 'task', '1')"))


def test_upgrade_and_downgrade_keep_data(engine, tmp_path):
    """有数据的库升级（加列）、再退回，数据都不丢。"""
    scripts = tmp_path / "migrations"
    shutil.copytree(migrate.BACKEND / "migrations", scripts, ignore=shutil.ignore_patterns("__pycache__"))
    head = migrate.head_revision()  # 练习迁移接在当前最新版本后面
    (scripts / "versions" / "zz_practice.py").write_text(EXTRA.replace("{head}", head), encoding="utf-8")
    cfg = migrate.alembic_config(scripts)

    migrate.upgrade(engine)  # 正式迁移 → 最新版本
    with engine.begin() as c:
        _seed(c)

    migrate.upgrade(engine, cfg)  # → 练习版本
    with engine.connect() as c:
        assert migrate.current_revision(c) == "practice"
        cols = {x["name"] for x in inspect(c).get_columns("workers")}
        assert {"phone", "shift_note"} <= cols
        assert c.execute(text("SELECT name, shift_note FROM workers")).one() == ("Petar", "n/a")
        assert c.execute(text("SELECT content_zh FROM tasks")).scalar() == "检查球磨机"
        assert c.execute(text("SELECT count(*) FROM task_workers")).scalar() == 1
        assert c.execute(text("SELECT count(*) FROM audit_log")).scalar() == 1
        with pytest.raises(DBAPIError):  # 留痕表仍然只能追加
            c.execute(text("DELETE FROM audit_log"))
        c.rollback()

    with engine.begin() as c:  # 退回上一版
        cfg.attributes["connection"] = c
        command.downgrade(cfg, head)
    with engine.connect() as c:
        assert migrate.current_revision(c) == head
        assert "phone" not in {x["name"] for x in inspect(c).get_columns("workers")}
        assert c.execute(text("SELECT name FROM workers")).scalar() == "Petar"
        assert c.execute(text("SELECT count(*) FROM task_workers")).scalar() == 1


def test_legacy_database_adopted_when_identical(engine):
    """以前用 create_all 建的库（没有版本记录）：结构一致就直接认领为最新版本。"""
    Base.metadata.create_all(engine)
    with engine.begin() as c:
        _seed(c)
    migrate.upgrade(engine)
    with engine.connect() as c:
        assert migrate.current_revision(c) == migrate.head_revision()
        assert c.execute(text("SELECT count(*) FROM tasks")).scalar() == 1


def test_legacy_database_refused_when_different(engine):
    Base.metadata.create_all(engine)
    with engine.begin() as c:
        c.execute(text("ALTER TABLE holidays DROP COLUMN kind"))
    with pytest.raises(migrate.SchemaMismatch) as e:
        migrate.upgrade(engine)
    assert "holidays" in str(e.value)


def test_0009_converts_old_teams(engine):
    """0009：原来的「倒班 offset + 基准日」「常白班」转换成循环设置，排班结果完全不变；员工补第一条班组记录。"""
    from datetime import date, timedelta

    from app.schedule_service import team_info
    from app.models import Team
    from app.shifts import Schedule, day_team, rotating
    from sqlalchemy.orm import Session

    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0008")
        c.execute(text("INSERT INTO shift_config (id, base_date, day_start, middle_start, night_start) "
                       "VALUES (1, '2026-11-01', '07:00:00', '15:00:00', '23:00:00')"))
        for i, (code, kind, off) in enumerate([("T1", "rotating", 4), ("T2", "rotating", 6), ("T3", "rotating", 0),
                                               ("T4", "rotating", 2), ("DAY", "day", None), ("X6", "manual", None)], 1):
            c.execute(text("INSERT INTO teams (id, code, name_zh, name_sr, name_en, kind, cycle_offset, sort_order) "
                           "VALUES (:i, :c, :c, :c, :c, :k, :o, :i)"), {"i": i, "c": code, "k": kind, "o": off})
        c.execute(text("INSERT INTO workers (id, name, team_id, is_active, created_at, extra) "
                       "VALUES (1, 'Petar', 2, true, CURRENT_TIMESTAMP, '{}')"))
    migrate.upgrade(engine)
    with Session(engine) as db:
        teams = {t.code: team_info(t) for t in db.query(Team).order_by(Team.id)}
        assert [t.is_main for t in teams.values()] == [True, True, True, True, False, False]
        assert teams["X6"].cycle is None
        new = Schedule(teams=tuple(teams.values()))
        old = Schedule(teams=(rotating(1, 4), rotating(2, 6), rotating(3, 0), rotating(4, 2), day_team(5)))
        for n in range(-30, 400):
            d = date(2026, 11, 1) + timedelta(days=n)
            for code, ot in zip(["T1", "T2", "T3", "T4", "DAY"], old.teams):
                assert new.shift_of(teams[code], d) == old.shift_of(ot, d), (code, d)
        row = db.execute(text("SELECT worker_id, effective_from, team_id FROM worker_schedules")).one()
        assert row[0] == 1 and str(row[1]) == "2000-01-01" and row[2] == 2


def test_0017_departments(engine):
    """0017：已有的班组、员工都归默认车间；角色里的「全部」改成「本车间」，加新权限；退回去也能恢复。"""
    import json

    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0016")
        c.execute(text("INSERT INTO teams (id, code, name_zh, name_sr, name_en, kind, pattern, cycle_start, holiday_off, "
                       "is_main, sort_order) VALUES (1, 'T1', '1班', 'S1', 'T1', 'cycle', '[\"day\"]', '2026-11-01', "
                       "false, true, 0)"))
        c.execute(text("INSERT INTO workers (id, name, team_id, is_active, created_at, extra) "
                       "VALUES (1, 'Petar', 1, true, CURRENT_TIMESTAMP, '{}')"))
        c.execute(text("INSERT INTO workers (id, name, team_id, is_active, created_at, extra) "
                       "VALUES (2, 'Ana', NULL, true, CURRENT_TIMESTAMP, '{}')"))
    migrate.upgrade(engine)
    with engine.connect() as c:
        # 0085：正在使用的单车间系统，原车间改为 EMM，另建四个空车间
        assert c.execute(text("SELECT id, code FROM departments ORDER BY id")).all() == [(i, f"D{i}") for i in range(1, 6)]
        assert c.execute(text("SELECT department_id FROM teams")).scalar() == 1
        assert {r[0] for r in c.execute(text("SELECT department_id FROM workers"))} == {1}
        perms = c.execute(text("SELECT permissions FROM roles WHERE code = 'leader'")).scalar()
        perms = json.loads(perms) if isinstance(perms, str) else perms
        assert perms["task.view"] == "dept" and perms["task.create"] == "team" and perms["worker.manage"] == "none"
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.downgrade(cfg, "0016")
    with engine.connect() as c:
        perms = c.execute(text("SELECT permissions FROM roles WHERE code = 'leader'")).scalar()
        perms = json.loads(perms) if isinstance(perms, str) else perms
        assert perms["task.view"] == "all" and "worker.manage" not in perms
        assert "department_id" not in {x["name"] for x in inspect(c).get_columns("teams")}


@pytest.mark.parametrize("departments, teams", [(1, 0), (2, 1)])
def test_0085_leaves_new_or_split_systems_alone(engine, departments, teams):
    """0085：新装的系统（没有班组）和已经分了车间的系统，不改名、不加车间。"""
    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0084")
        if departments == 2:
            c.execute(text("INSERT INTO departments (id, code, name_zh, name_sr, name_en, sort_order, is_active, created_at) "
                           "VALUES (2, 'D2', '二', 'Dva', 'Two', 1, true, CURRENT_TIMESTAMP)"))
        if teams:
            c.execute(text("INSERT INTO teams (id, code, name_zh, name_sr, name_en, kind, pattern, cycle_start, "
                           "holiday_off, is_main, sort_order, department_id) VALUES (1, 'T1', '1班', 'S1', 'T1', 'cycle', "
                           "'[\"day\"]', '2026-11-01', false, true, 0, 1)"))
        before = c.execute(text("SELECT id, name_zh FROM departments ORDER BY id")).all()
    migrate.upgrade(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT id, name_zh FROM departments ORDER BY id")).all() == before


def test_0086_puts_existing_units_into_workshops(engine):
    """0086：现场的三个单位按名称归入车间，单位和班组本身不变；对不上名字又没有班组的不归任何车间。"""
    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0085")
        c.execute(text("UPDATE departments SET name_zh = '电工班组' WHERE id = 1"))
        for i, name in ((2, "机械班组"), (3, "浮磨一车间"), (4, "别的")):
            c.execute(text("INSERT INTO departments (id, code, name_zh, name_sr, name_en, sort_order, is_active, created_at) "
                           "VALUES (:i, :c, :n, :n, :n, :i, true, CURRENT_TIMESTAMP)"), {"i": i, "c": f"D{i}", "n": name})
        c.execute(text("INSERT INTO teams (id, code, name_zh, name_sr, name_en, kind, pattern, cycle_start, "
                       "holiday_off, is_main, sort_order, department_id) VALUES (1, 'T1', '1班', 'S1', 'T1', 'cycle', "
                       "'[\"day\"]', '2026-11-01', false, true, 0, 1)"))
    migrate.upgrade(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT d.name_zh, w.name_zh FROM departments d LEFT JOIN workshops w ON w.id = d.workshop_id "
                              "ORDER BY d.id")).all() == [("电工班组", "EMM车间"), ("机械班组", "EMM车间"),
                                                          ("浮磨一车间", "GF1"), ("别的", None)]
        assert c.execute(text("SELECT count(*) FROM workshops")).scalar() == 5


def test_0085_assigns_shared_rows_to_emm(engine):
    """0085：没指定车间的员工归 EMM。行数超过数据库的参数上限（SQLite 32766、PostgreSQL 65535）也能升级。"""
    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0084")
        c.execute(text("INSERT INTO teams (id, code, name_zh, name_sr, name_en, kind, pattern, cycle_start, "
                       "holiday_off, is_main, sort_order, department_id) VALUES (1, 'T1', '1班', 'S1', 'T1', 'cycle', "
                       "'[\"day\"]', '2026-11-01', false, true, 0, 1)"))
        c.execute(text("INSERT INTO workers (id, name, is_active, created_at, extra) "
                       "VALUES (:id, 'x', true, CURRENT_TIMESTAMP, '{}')"), [{"id": i} for i in range(1, 70001)])
    migrate.upgrade(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM workers WHERE department_id = 1")).scalar() == 70000
        assert c.execute(text("SELECT count(*) FROM departments")).scalar() == 5


def test_0022_night_on_end_day(engine):
    """0022：夜班改为记在下班那天。按旧规则和新规则算出的实际上班时间完全一样；夜班的出勤、加班挪到下一天；
    前一晚上了夜班、休息日记的请假去掉（新规则下这天就是那个夜班）。"""
    from datetime import date, datetime, time, timedelta

    from app.schedule_service import _load_base
    from sqlalchemy.orm import Session

    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0021")
        c.execute(text("INSERT INTO shift_config (id, day_start, middle_start, night_start) "
                       "VALUES (1, '07:00:00', '15:00:00', '23:00:00')"))
        teams = [(1, '["day","day","middle","middle","night","night","off","off"]', "2026-10-28", "cycle"),
                 (2, '["07:00-12:00,23:00-03:00","off","night"]', "2026-11-01", "cycle"),
                 (3, None, None, "manual")]
        for tid, pat, start, kind in teams:
            c.execute(text("INSERT INTO teams (id, department_id, code, name_zh, name_sr, name_en, kind, pattern, "
                           "cycle_start, holiday_off, is_main, sort_order) VALUES (:i, 1, :c, :c, :c, :c, :k, :p, :s, "
                           "false, true, :i)"), {"i": tid, "c": f"T{tid}", "k": kind, "p": pat, "s": start})
        c.execute(text("INSERT INTO users (id, username, password_hash, full_name, role, lang, is_active, created_at, "
                       "failed_logins, must_change_password) VALUES (1, 'admin', 'x', 'A', 'admin', 'zh', true, "
                       "CURRENT_TIMESTAMP, 0, false)"))
        for d, k in (("2026-11-10", "night"), ("2026-11-11", "day")):  # 不固定班组：一个夜班接一个白班
            c.execute(text("INSERT INTO team_shift_overrides (team_id, day, shift_kind, hours, note, created_by, "
                           "created_at) VALUES (3, :d, :k, NULL, 'x', 1, CURRENT_TIMESTAMP)"), {"d": d, "k": k})
        c.execute(text("INSERT INTO workers (id, name, team_id, is_active, created_at, extra, department_id) "
                       "VALUES (1, 'Petar', 1, true, CURRENT_TIMESTAMP, '{}', 1)"))
        c.execute(text("INSERT INTO worker_schedules (worker_id, effective_from, team_id, pattern, holiday_off, note, "
                       "created_at) VALUES (1, '2000-01-01', 1, NULL, false, '', CURRENT_TIMESTAMP)"))
        # 1 班 11-01 夜班（旧规则 11-01 23:00 开始）：病假；11-02 夜班上了；11-03 休息日记了请假；11-04 休息日病假
        for d, st in (("2026-11-01", "sick"), ("2026-11-03", "leave"), ("2026-11-04", "sick")):
            c.execute(text("INSERT INTO attendance (worker_id, day, status, shift_kind, team_id, note, source, "
                           "updated_by, updated_at) VALUES (1, :d, :s, NULL, NULL, '', 'manual', 1, CURRENT_TIMESTAMP)"),
                      {"d": d, "s": st})
        c.execute(text("INSERT INTO overtime (day, shift_kind, worker_id, team_id, until, note, created_by, created_at) "
                       "VALUES ('2026-11-02', 'night', 1, NULL, '2026-11-03 06:00:00+00', '', 1, CURRENT_TIMESTAMP)"))

    def old_windows(entry, d):  # 旧规则：夜班从当天 23:00 开始，凌晨开始的段在第二天
        t = {"day": ("07:00", "15:00"), "middle": ("15:00", "23:00"), "night": ("23:00", "07:00")}
        segs = [t[entry]] if entry in t else [] if entry == "off" else [tuple(x.split("-")) for x in entry.split(",")]
        out = set()
        for a, b in segs:
            st = datetime.combine(d, time.fromisoformat(a))
            if st.time() < time(7):
                st += timedelta(days=1)
            en = datetime.combine(st.date(), time.fromisoformat(b))
            if en <= st:
                en += timedelta(days=1)
            out.add((st, en))
        return out

    old_pat = {1: ["day", "day", "middle", "middle", "night", "night", "off", "off"],
               2: ["07:00-12:00,23:00-03:00", "off", "night"]}
    old_start = {1: date(2026, 10, 28), 2: date(2026, 11, 1)}
    old_ovr = {date(2026, 11, 10): "night", date(2026, 11, 11): "day"}

    def old_entry(tid, d):
        if tid == 3:
            return old_ovr.get(d, "off")
        return old_pat[tid][(d - old_start[tid]).days % len(old_pat[tid])]

    migrate.upgrade(engine)
    with Session(engine) as db:
        sched = _load_base(db)
        for tid in (1, 2, 3):
            team = sched.team(tid)
            old, new = set(), set()
            for n in range(-5, 40):
                d = date(2026, 11, 1) + timedelta(days=n)
                old |= old_windows(old_entry(tid, d), d)
                new |= set(sched.entry_hours(sched.team_entry(team, d), d))
            lo, hi = datetime(2026, 11, 1), datetime(2026, 12, 1)
            assert {w for w in old if lo <= w[0] < hi} == {w for w in new if lo <= w[0] < hi}, tid
        assert sched.teams[0].cycle.pattern == ("day", "day", "middle", "middle", "off", "night", "night", "off")
        rows = db.execute(text("SELECT day, status FROM attendance ORDER BY day")).all()
        # 11-01 夜班病假 → 11-02；11-03 的请假去掉（11-03 的班 = 11-02 晚上上过的夜班）；11-04 不动
        assert [(str(d), s) for d, s in rows] == [("2026-11-02", "sick"), ("2026-11-04", "sick")]
        assert str(db.execute(text("SELECT day FROM overtime")).scalar()) == "2026-11-03"
    with engine.begin() as c:  # 退回去：循环恢复
        cfg.attributes["connection"] = c
        command.downgrade(cfg, "0021")
    with engine.connect() as c:
        p = c.execute(text("SELECT pattern FROM teams WHERE id = 1")).scalar()
        import json
        assert (json.loads(p) if isinstance(p, str) else p) == old_pat[1]


def test_alembic_ini_is_ascii():
    """中文 Windows 上 Alembic 按 GBK 读 alembic.ini，里面不能有非 ASCII 字符（2026-11-23 实际踩到）。"""
    data = (migrate.BACKEND / "alembic.ini").read_bytes()
    assert all(b < 128 for b in data)


def test_0021_schedule_why(engine):
    """0021：角色加「看排班原因」权限，按以前的规则给默认值（班长等 → 本车间，成员 → 不能）；退回去也能去掉。"""
    import json

    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0020")
    migrate.upgrade(engine)

    def perms(c, code):
        p = c.execute(text("SELECT permissions FROM roles WHERE code = :c"), {"c": code}).scalar()
        return json.loads(p) if isinstance(p, str) else p

    with engine.connect() as c:
        assert perms(c, "leader")["schedule.why"] == "dept"
        assert perms(c, "member")["schedule.why"] == "none"
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.downgrade(cfg, "0020")
    with engine.connect() as c:
        assert "schedule.why" not in perms(c, "leader")


def test_fresh_install_has_no_demo_teams(tmp_path, monkeypatch):
    """正式安装（SEED_DEMO 没开）：只有默认车间、班次时间、内置角色、管理员；没有班组、员工、班长账号。再启动一次不重复建。"""
    from sqlalchemy.orm import Session

    from app import seed as seed_mod
    from app.config import get_settings
    from app.models import Department, Role, ShiftConfig, Team, User, Worker

    eng = make_engine(f"sqlite:///{tmp_path}/fresh.db")
    migrate.upgrade(eng)
    monkeypatch.setattr(get_settings(), "seed_demo", False)
    for _ in range(2):
        with Session(eng) as db:
            seed_mod.seed(db)
    with Session(eng) as db:
        assert db.query(Team).count() == 0 and db.query(Worker).count() == 0
        assert [u.role for u in db.query(User)] == ["admin"]
        assert db.query(Department).count() == 1 and db.get(ShiftConfig, 1) is not None
        assert {r.code for r in db.query(Role)} >= {"leader", "deputy", "member"}
    eng.dispose()


def test_equipment_parts_migration_preserves_existing_tasks(engine):
    cfg = migrate.alembic_config()
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0026")
    with engine.begin() as conn:
        _seed(conn)
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0044")  # 0045 把这三列挪到了 task_equipment
    with engine.connect() as conn:
        existing = conn.execute(text(
            "SELECT content_zh, equipment_part_id, fault_category, classify_source FROM tasks"
        )).one()
        assert existing == ("检查球磨机", None, None, None)
        part_columns = {col["name"]: col for col in inspect(conn).get_columns("equipment_parts")}
        assert all(part_columns[col]["default"] is not None for col in ("created_at", "is_active", "sort_order"))
        fk = next(f for f in inspect(conn).get_foreign_keys("tasks") if f["constrained_columns"] == ["equipment_part_id"])
        assert fk["referred_table"] == "equipment_parts"
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "0026")
    with engine.connect() as conn:
        assert "equipment_parts" not in inspect(conn).get_table_names()
        assert conn.execute(text("SELECT content_zh FROM tasks")).scalar_one() == "检查球磨机"
        assert conn.execute(text("SELECT count(*) FROM task_workers")).scalar_one() == 1



def test_0032_inherits_engineer_request_scope_without_granting_stock_authority(engine):
    """Existing workshop engineers may request for their tasks but do not gain stock authority."""
    import json
    from app.models import Role

    cfg = migrate.alembic_config()
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "0031")
        connection.execute(Role.__table__.insert().values(code="engineer_stock_test", name_zh="工程师",
            name_sr="Inzenjer", name_en="Engineer", permissions={"task.create": "dept", "task.edit": "dept",
            "task.status": "self", "equipment.manage": "dept"}, login_mode="password", show_on_top=False,
            sort_order=0, is_builtin=False))
    migrate.upgrade(engine)
    with engine.connect() as connection:
        value = connection.execute(text("SELECT permissions FROM roles WHERE code='engineer_stock_test'")).scalar_one()
        value = json.loads(value) if isinstance(value, str) else value
        assert value["spare.view"] == "dept" and value["spare.request"] == "dept"
        assert value["task.edit"] == "dept"
        for field in ("receive", "issue", "manage", "adjust", "import", "export"):
            assert value["spare." + field] == "none"


def test_0045_moves_classification_to_each_device(engine):
    """0045：第一台设备的部件 / 类别 / 判断来源和 0044 的附加设备都并进 task_equipment；退回时还原。"""
    cfg = migrate.alembic_config()
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0044")
    with engine.begin() as c:
        _seed(c)
        for eid in (1, 2, 3):
            c.execute(text(
                "INSERT INTO equipment (id, code, name_zh, source_lang, translation_status, is_active, model, "
                "created_by, updated_by, created_at, updated_at) VALUES (:id, :code, '设备', 'zh', 'done', true, '', "
                "1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"), {"id": eid, "code": f"M45-{eid}"})
        c.execute(text("INSERT INTO equipment_parts (id, equipment_id, name_zh, sort_order, is_active, no_spare, created_at) "
                       "VALUES (9, 1, '电机', 0, true, false, CURRENT_TIMESTAMP)"))
        c.execute(text("UPDATE tasks SET equipment_id = 1, equipment_part_id = 9, fault_category = 'electrical', "
                       "classify_source = 'manual' WHERE id = 1"))
        c.execute(text("INSERT INTO task_extra_equipment (task_id, equipment_id, position) VALUES (1, 3, 1), (1, 2, 2)"))
    migrate.upgrade(engine)
    with engine.connect() as c:
        rows = c.execute(text("SELECT equipment_id, position, result, equipment_part_id, fault_category, classify_source "
                              "FROM task_equipment WHERE task_id = 1 ORDER BY position")).all()
        assert [tuple(r) for r in rows] == [(1, 0, None, 9, "electrical", "manual"),
                                            (3, 1, None, None, None, "ai"), (2, 2, None, None, None, "ai")]
        assert "task_extra_equipment" not in inspect(c).get_table_names()
        assert "equipment_part_id" not in {col["name"] for col in inspect(c).get_columns("tasks")}
    with engine.begin() as c:
        c.execute(text("UPDATE task_equipment SET result = 'pending' WHERE equipment_id = 3"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "0044")
    with engine.connect() as c:
        assert tuple(c.execute(text("SELECT equipment_id, equipment_part_id, fault_category, classify_source "
                                    "FROM tasks WHERE id = 1")).one()) == (1, 9, "electrical", "manual")
        assert [tuple(r) for r in c.execute(text(
            "SELECT equipment_id, position FROM task_extra_equipment ORDER BY position")).all()] == [(3, 1), (2, 2)]


def test_0075_wincc_defaults_and_deleted_sources(engine):
    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0074")
        c.execute(text("INSERT INTO wincc_sources(code,name,allowed_ip) VALUES ('A','DEMO_A','')"))
        c.execute(text(
            "INSERT INTO wincc_points(source,item_id,alias,name_zh,name_sr,name_en,unit,kind,lo,hi) "
            "VALUES ('B','DEMO_B','','','','','','number',10,10)"))
    migrate.upgrade(engine)
    with engine.connect() as c:
        sources = c.execute(text("SELECT code,deleted FROM wincc_sources ORDER BY code")).all()
        assert sources == [("A", False), ("B", True)]
        assert c.execute(text("SELECT lo,hi,lo_delay,hi_delay FROM wincc_points")).one() == (10, 10, 5, 5)


@pytest.mark.parametrize("teams", [False, True])
def test_0086_keeps_plant_of_units_outside_concentrator(engine, teams):
    """0086：归采矿厂、市场处的单位在对应的厂下建车间（名字对得上也一样）；降级把厂写回单位。"""
    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0085")
        for i, name, plant in ((2, "机械班组", "mining"), (3, "别的", "market")):
            c.execute(text("INSERT INTO departments (id, code, name_zh, name_sr, name_en, sort_order, is_active, "
                           "created_at, plant) VALUES (:i, :c, :n, :n, :n, :i, true, CURRENT_TIMESTAMP, :p)"),
                      {"i": i, "c": f"D{i}", "n": name, "p": plant})
        if teams:
            c.execute(text("INSERT INTO teams (id, code, name_zh, name_sr, name_en, kind, pattern, cycle_start, "
                           "holiday_off, is_main, sort_order, department_id) VALUES (1, 'T1', '1班', 'S1', 'T1', 'cycle', "
                           "'[\"day\"]', '2026-11-01', false, true, 0, 2)"))
    migrate.upgrade(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT d.id, w.name_zh, w.plant FROM departments d JOIN workshops w ON w.id = d.workshop_id "
                              "WHERE d.id > 1 ORDER BY d.id")).all() == [(2, "机械班组", "mining"), (3, "别的", "market")]
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.downgrade(cfg, "0085")
        assert c.execute(text("SELECT plant FROM departments ORDER BY id")).scalars().all() == [
            "concentrator", "mining", "market"]


def test_0087_downgrade_moves_shops_of_added_divisions(engine):
    """0087：车间必须归一个现有厂部（外键）；降级时新增厂部下的车间归到选矿厂。"""
    cfg = migrate.alembic_config()
    migrate.upgrade(engine)
    insert = ("INSERT INTO workshops (name_zh, name_sr, name_en, plant, sort_order, created_at) "
              "VALUES (:n, :n, :n, :p, 9, CURRENT_TIMESTAMP)")
    with engine.connect() as c:
        keys = inspect(c).get_foreign_keys("workshops")
        assert [(k["constrained_columns"], k["referred_table"]) for k in keys] == [(["plant"], "plants")]
    with engine.begin() as c:
        c.execute(text("INSERT INTO plants (code, name_zh, name_sr, name_en, sort_order) VALUES ('p1', 'x', 'x', 'x', 9)"))
        c.execute(text(insert), {"n": "锅炉", "p": "p1"})
        cfg.attributes["connection"] = c
        command.downgrade(cfg, "0086")
        assert c.execute(text("SELECT plant FROM workshops WHERE name_zh = '锅炉'")).scalar() == "concentrator"


def test_0093_plant_owner(engine, caplog):
    import json

    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0092")
        _seed(c)
        plants = dict(c.execute(text("SELECT code, id FROM plants")).all())
        mine, default = plants["mining"], plants["concentrator"]
        c.execute(text("INSERT INTO workshops (id, name_zh, name_sr, name_en, plant, sort_order, created_at) "
                       "VALUES (9, '矿', 'M', 'M', 'mining', 0, CURRENT_TIMESTAMP)"))
        c.execute(text("UPDATE departments SET workshop_id=9 WHERE id=1"))
        c.execute(text("INSERT INTO departments (id, code, name_zh, name_sr, name_en, sort_order, created_at) "
                       "VALUES (2, 'D2', '直属', 'D', 'D', 2, CURRENT_TIMESTAMP)"))
        c.execute(text("INSERT INTO equipment (id, code, source_lang, translation_status, department_id, "
                       "created_by, updated_by, created_at, updated_at) VALUES "
                       "(1, 'A', 'zh', 'done', 1, 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP), "
                       "(2, 'B', 'zh', 'done', NULL, 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"))
        c.execute(text("INSERT INTO projects (team_id, source_lang, translation_status, created_by, updated_by, "
                       "created_at, updated_at) VALUES (1, 'zh', 'done', 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"))
        c.execute(text("INSERT INTO spare_parts (id, code, department_id, created_by, updated_by, created_at, updated_at) "
                       "VALUES (1, 'S', 1, 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"))
        c.execute(text("INSERT INTO spare_balances (id, spare_id, location) VALUES (1, 1, 'A')"))
        c.execute(text("INSERT INTO spare_movements (client_id, group_id, department_id, spare_id, balance_id, kind, "
                       "quantity, before_qty, after_qty, user_id, at) VALUES ('m','g',1,1,1,'in',1,0,1,1,CURRENT_TIMESTAMP)"))
        c.execute(text('INSERT INTO ai_reports (id, department_id, team_id, created_at, start, "end", lang, status, model) '
                       "VALUES (:id,:dept,:team,CURRENT_TIMESTAMP,'2026-12-01','2026-12-01','zh','done','')"),
                  [dict(id=1, dept=2, team=1), dict(id=2, dept=None, team=1), dict(id=3, dept=None, team=None)])
        c.execute(text("INSERT INTO wincc_sources (code, name, allowed_ip) VALUES ('A', 'A', '')"))
        c.execute(text("INSERT INTO wincc_out_pushes (name, url_enc) VALUES ('a', ''), ('b', '')"))
        c.execute(text("DELETE FROM wincc_out_pushes WHERE id=2"))

    for attempt in range(2):
        with engine.begin() as c:
            cfg.attributes["connection"] = c
            command.upgrade(cfg, "0093")
            for table in ("departments", "equipment"):
                assert c.scalars(text(f"SELECT plant_id FROM {table} ORDER BY id")).all() == [mine, default]
            for table in ("tasks", "projects", "spare_movements"):
                assert c.scalars(text(f"SELECT plant_id FROM {table}")).one() == mine
            assert c.scalars(text("SELECT plant_id FROM ai_reports ORDER BY id")).all() == [default, mine, None]
            assert "ai_reports 无法确定归属 1 条" in caplog.text
            assert c.scalar(text("SELECT plant_id FROM wincc_sources")) == default
            assert c.scalar(text("SELECT plant_id FROM wincc_out_pushes")) == default
            assert c.scalar(text("SELECT count(*) FROM task_workers")) == 1
            value = c.scalar(text("SELECT value FROM app_settings WHERE key='instance_id'"))
            if engine.dialect.name == "sqlite":
                value = json.loads(value)
            assert uuid.UUID(value).version == 4
            if attempt == 0:
                instance = value
                command.downgrade(cfg, "0092")
                assert "plant_id" not in {col["name"] for col in inspect(c).get_columns("tasks")}
                assert c.scalar(text("SELECT content_zh FROM tasks")) == "检查球磨机"
            else:
                assert value == instance
                c.execute(text("INSERT INTO wincc_out_pushes (name, url_enc) VALUES ('c', '')"))
                assert c.scalar(text("SELECT id FROM wincc_out_pushes WHERE name='c'")) == 3


def test_0093_missing_concentrator(engine):
    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0092")
        c.execute(text("DELETE FROM plants WHERE code='concentrator'"))
        with pytest.raises(RuntimeError, match="concentrator"):
            command.upgrade(cfg, "0093")
