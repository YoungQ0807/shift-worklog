"""Keep monthly maintenance only and preserve old windows with exact timestamps."""

from datetime import datetime, time, timedelta, timezone

import sqlalchemy as sa
from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade():
    # A literal default lets SQLite add NOT NULL columns without rebuilding a
    # table referenced by work_plans. Every existing row is backfilled below;
    # the application always explicitly supplies the validated time range.
    for name in ("starts_at", "ends_at"):
        op.add_column("maintenance_windows", sa.Column(
            name, sa.DateTime(timezone=True), nullable=False, server_default="1970-01-01 00:00:00+00:00",
        ))
    from app.config import get_settings

    connection = op.get_bind()
    tz = get_settings().tz
    windows = sa.table("maintenance_windows", sa.column("id", sa.Integer), sa.column("kind", sa.String),
                       sa.column("department_id", sa.Integer),
                       sa.column("start_date", sa.Date), sa.column("end_date", sa.Date),
                       sa.column("starts_at", sa.DateTime(timezone=True)), sa.column("ends_at", sa.DateTime(timezone=True)))
    plans = sa.table("work_plans", sa.column("id", sa.Integer), sa.column("mode", sa.String),
                     sa.column("department_id", sa.Integer), sa.column("maintenance_window_id", sa.Integer),
                     sa.column("starts_at", sa.DateTime(timezone=True)), sa.column("due_at", sa.DateTime(timezone=True)))
    annual_windows = connection.scalar(sa.select(sa.func.count()).select_from(windows).where(windows.c.kind == "annual"))
    annual_plans = connection.scalar(sa.select(sa.func.count()).select_from(plans).where(plans.c.mode == "annual"))
    for row in connection.execute(sa.select(windows.c.id, windows.c.start_date, windows.c.end_date)).all():
        starts_at = datetime.combine(row.start_date, time.min, tz).astimezone(timezone.utc)
        ends_at = datetime.combine(row.end_date + timedelta(days=1), time.min, tz).astimezone(timezone.utc)
        connection.execute(windows.update().where(windows.c.id == row.id).values(starts_at=starts_at, ends_at=ends_at))
    connection.execute(windows.update().where(windows.c.kind == "annual").values(kind="monthly"))
    connection.execute(plans.update().where(plans.c.mode == "annual").values(mode="monthly"))
    now = datetime.now(timezone.utc)
    bound_waiting_plans = 0
    for plan in connection.execute(sa.select(plans.c.id, plans.c.department_id).where(
        plans.c.mode == "monthly", plans.c.maintenance_window_id.is_(None),
        plans.c.starts_at.is_(None), plans.c.due_at.is_(None),
    )).all():
        window = connection.execute(sa.select(windows.c.id, windows.c.starts_at, windows.c.ends_at).where(
            windows.c.department_id == plan.department_id, windows.c.kind == "monthly", windows.c.ends_at > now,
        ).order_by(windows.c.starts_at, windows.c.id).limit(1)).first()
        if window is not None:
            connection.execute(plans.update().where(plans.c.id == plan.id).values(
                maintenance_window_id=window.id, starts_at=window.starts_at, due_at=window.ends_at,
            ))
            bound_waiting_plans += 1
    if annual_windows or annual_plans or bound_waiting_plans:
        import json

        log = sa.table("audit_log", sa.column("at", sa.DateTime(timezone=True)), sa.column("user_id", sa.Integer),
                       sa.column("action", sa.String), sa.column("entity", sa.String), sa.column("entity_id", sa.String),
                       sa.column("field", sa.String), sa.column("old_value", sa.Text), sa.column("new_value", sa.Text))
        connection.execute(log.insert().values(
            at=now, user_id=None, action="update", entity="system", entity_id="0031",
            field="work_plan", old_value=json.dumps({"annual_windows": annual_windows, "annual_plans": annual_plans}),
            new_value=json.dumps({"mode": "monthly", "records_preserved": True,
                                  "bound_waiting_plans": bound_waiting_plans}),
        ))


def downgrade():
    # Date summaries remain available, but the intentional annual->monthly
    # conversion is not reversed: there is no reliable way to infer old types.
    op.drop_column("maintenance_windows", "ends_at")
    op.drop_column("maintenance_windows", "starts_at")
