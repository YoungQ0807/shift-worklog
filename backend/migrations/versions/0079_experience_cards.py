"""维修经验卡、启用时间及确认权限。"""
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0079"
down_revision = "0078"
branch_labels = depends_on = None


def _settings(add):
    db = op.get_bind()
    table = sa.table("app_settings", sa.column("key"), sa.column("value", sa.JSON))
    if add:
        db.execute(table.insert().values(key="experience_since", value=datetime.now(timezone.utc).isoformat()))
    else:
        db.execute(table.delete().where(table.c.key.in_(("experience_since", "experience_enabled"))))
    roles = sa.table("roles", sa.column("id"), sa.column("code"), sa.column("is_builtin", sa.Boolean),
                     sa.column("permissions", sa.JSON))
    defaults = {"leader": "team", "deputy": "team", "dept_admin": "dept"}
    for ident, code, builtin, raw in db.execute(sa.select(roles)).all():
        perms = dict(raw or {})
        if add:
            perms["experience.confirm"] = defaults.get(code, "none") if builtin else "none"
        else:
            perms.pop("experience.confirm", None)
        db.execute(roles.update().where(roles.c.id == ident).values(permissions=perms))


def upgrade():
    dt = sa.DateTime(timezone=True)
    op.add_column("tasks", sa.Column("experience_at", dt))
    op.create_index("ix_tasks_experience_at", "tasks", ["experience_at"])
    op.create_table(
        "experience_cards",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("tasks.id"), nullable=False),
        sa.Column("last_task_id", sa.Integer(), sa.ForeignKey("tasks.id"), nullable=False),
        sa.Column("equipment_id", sa.Integer(), sa.ForeignKey("equipment.id"), nullable=False),
        sa.Column("rev", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(12), nullable=False, server_default="queued"),
        *(sa.Column(k, sa.Boolean(), nullable=False, server_default=sa.false())
          for k in ("reopened", "edited", "needs_draft")),
        sa.Column("source_lang", sa.String(5), nullable=False, server_default="zh"),
        *(sa.Column(k, sa.JSON(), nullable=False, server_default="{}")
          for k in ("fields", "evidence", "field_langs", "pending")),
        sa.Column("translation_status", sa.String(10), nullable=False, server_default="done"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_at", dt),
        sa.Column("confirmed_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("confirmed_at", dt),
        sa.Column("updated_at", dt, nullable=False),
        sa.UniqueConstraint("task_id", "equipment_id"),
    )
    op.create_index("ix_experience_cards_last_task_id", "experience_cards", ["last_task_id"])
    op.create_index("ix_experience_cards_translation_status", "experience_cards", ["translation_status"])
    op.create_index("ix_experience_due", "experience_cards", ["status", "next_at"])
    op.create_index("ix_experience_related", "experience_cards", ["equipment_id", "status"])
    _settings(True)


def downgrade():
    _settings(False)
    op.drop_table("experience_cards")
    op.drop_index("ix_tasks_experience_at", table_name="tasks")
    op.drop_column("tasks", "experience_at")
