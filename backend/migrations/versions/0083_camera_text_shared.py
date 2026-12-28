"""监控拓扑图待翻译项区分短标签和备注。旧记录来源不明，默认不共用。"""

import sqlalchemy as sa
from alembic import op

revision = "0083"
down_revision = "0082"
branch_labels = depends_on = None


def upgrade():
    op.add_column("camera_texts", sa.Column("shared", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column("camera_texts", "shared")
