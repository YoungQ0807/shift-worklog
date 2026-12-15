"""AI 智能问答、设备资料库（用户 2026-12-15）：
- equipment_docs / equipment_doc_chunks：设备的图纸、说明书，抽出的文字分段
- ai_questions：问答记录
- 角色权限加 ai.ask（AI 问答）：已有角色里能新建任务的（班长、副班长、车间管理员……）→ 本车间；其他 → 不能
- 角色权限加 equipment.docs（设备资料上传 / 删除）：先和原来的 equipment.manage 一样

Revision ID: 0039
Revises: 0038
"""

import sqlalchemy as sa
from alembic import op

revision = "0039"
down_revision = "0038"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "equipment_docs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("equipment_id", sa.Integer, sa.ForeignKey("equipment.id"), nullable=False, index=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False, server_default="manual"),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("path", sa.String(300), nullable=False),
        sa.Column("content_type", sa.String(120), nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("pages", sa.Integer),
        sa.Column("text_status", sa.String(8), nullable=False, server_default="none"),
        sa.Column("text_chars", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true(), index=True),
        sa.Column("created_by", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_by", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "equipment_doc_chunks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("doc_id", sa.Integer, sa.ForeignKey("equipment_docs.id"), nullable=False, index=True),
        sa.Column("page", sa.Integer),
        sa.Column("seq", sa.Integer, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
    )
    op.create_table(
        "ai_questions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("department_id", sa.Integer, sa.ForeignKey("departments.id")),
        sa.Column("question", sa.Text, nullable=False),
        sa.Column("answer", sa.Text, nullable=False, server_default=""),
        sa.Column("lang", sa.String(5), nullable=False),
        sa.Column("tools", sa.JSON, nullable=False, server_default="[]"),
        sa.Column("status", sa.String(8), nullable=False, server_default="ok"),
        sa.Column("error", sa.Text),
        sa.Column("tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("rating", sa.Integer),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, index=True),
    )
    conn = op.get_bind()
    roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("permissions", sa.JSON))
    for rid, perms in conn.execute(sa.select(roles.c.id, roles.c.permissions)).all():
        perms = dict(perms or {})
        new = dict(perms)
        if "ai.ask" not in new:
            create = new.get("task.create", "none")
            new["ai.ask"] = "all" if create == "all" else "dept" if create != "none" else "none"
        if "equipment.docs" not in new:  # 设备资料上传 / 删除：先和「设备台账」一样，以后在角色权限里单独改
            new["equipment.docs"] = new.get("equipment.manage", "none")
        if new != perms:
            conn.execute(roles.update().where(roles.c.id == rid).values(permissions=new))


def downgrade() -> None:
    conn = op.get_bind()
    roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("permissions", sa.JSON))
    for rid, perms in conn.execute(sa.select(roles.c.id, roles.c.permissions)).all():
        perms = dict(perms or {})
        removed = [perms.pop(k, None) for k in ("ai.ask", "equipment.docs")]
        if any(v is not None for v in removed):
            conn.execute(roles.update().where(roles.c.id == rid).values(permissions=perms))
    op.drop_table("ai_questions")
    op.drop_table("equipment_doc_chunks")
    op.drop_table("equipment_docs")
