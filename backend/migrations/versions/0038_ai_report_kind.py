"""AI 报告加「定期报表」：kind（manual / daily / weekly / monthly）、飞书发送结果；系统自动生成的没有发起人。

Revision ID: 0038
Revises: 0037
"""
import sqlalchemy as sa
from alembic import op

revision = "0038"
down_revision = "0037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 已有的报告都是页面上手动发起的
    with op.batch_alter_table("ai_reports") as batch_op:
        batch_op.add_column(sa.Column("kind", sa.String(length=10), nullable=False, server_default="manual"))
        batch_op.add_column(sa.Column("feishu_status", sa.String(length=300), nullable=True))
        batch_op.alter_column("created_by", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    with op.batch_alter_table("ai_reports") as batch_op:
        batch_op.alter_column("created_by", existing_type=sa.Integer(), nullable=False)
        batch_op.drop_column("feishu_status")
        batch_op.drop_column("kind")
