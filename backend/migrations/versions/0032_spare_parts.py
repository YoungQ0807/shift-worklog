"""Workshop spares, reservations and a deduplicated stock ledger."""
from alembic import op
import sqlalchemy as sa
import json
revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('spare_import_batches',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('department_id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('mode', sa.String(length=12), nullable=False),
    sa.Column('lang', sa.String(length=5), nullable=False),
    sa.Column('payload', sa.JSON(), nullable=False),
    sa.Column('status', sa.String(length=12), server_default='draft', nullable=False),
    sa.Column('result', sa.JSON(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['department_id'], ['departments.id'], name=op.f('fk_spare_import_batches_department_id_departments')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_spare_import_batches_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_spare_import_batches'))
    )
    with op.batch_alter_table('spare_import_batches', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_spare_import_batches_department_id'), ['department_id'], unique=False)

    op.create_table('spare_parts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('department_id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=80), nullable=False),
    sa.Column('name_zh', sa.Text(), nullable=True),
    sa.Column('name_sr', sa.Text(), nullable=True),
    sa.Column('name_en', sa.Text(), nullable=True),
    sa.Column('note_zh', sa.Text(), nullable=True),
    sa.Column('note_sr', sa.Text(), nullable=True),
    sa.Column('note_en', sa.Text(), nullable=True),
    sa.Column('source_lang', sa.String(length=5), server_default='zh', nullable=False),
    sa.Column('model', sa.String(length=200), server_default='', nullable=False),
    sa.Column('unit', sa.String(length=12), server_default='piece', nullable=False),
    sa.Column('minimum_qty', sa.Numeric(precision=18, scale=3), server_default='0', nullable=False),
    sa.Column('photo_path', sa.String(length=255), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_by', sa.Integer(), nullable=False),
    sa.Column('updated_by', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_spare_parts_created_by_users')),
    sa.ForeignKeyConstraint(['department_id'], ['departments.id'], name=op.f('fk_spare_parts_department_id_departments')),
    sa.ForeignKeyConstraint(['updated_by'], ['users.id'], name=op.f('fk_spare_parts_updated_by_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_spare_parts')),
    sa.UniqueConstraint('department_id', 'code', name=op.f('uq_spare_parts_department_id'))
    )
    with op.batch_alter_table('spare_parts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_spare_parts_department_id'), ['department_id'], unique=False)

    op.create_table('spare_balances',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('spare_id', sa.Integer(), nullable=False),
    sa.Column('location', sa.String(length=120), nullable=False),
    sa.Column('quantity', sa.Numeric(precision=18, scale=3), server_default='0', nullable=False),
    sa.Column('reserved_qty', sa.Numeric(precision=18, scale=3), server_default='0', nullable=False),
    sa.Column('version', sa.Integer(), server_default='0', nullable=False),
    sa.Column('initialized', sa.Boolean(), server_default=sa.text('0'), nullable=False),
    sa.CheckConstraint('quantity >= 0 AND reserved_qty >= 0 AND quantity >= reserved_qty', name=op.f('ck_spare_balances_valid_stock')),
    sa.ForeignKeyConstraint(['spare_id'], ['spare_parts.id'], name=op.f('fk_spare_balances_spare_id_spare_parts')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_spare_balances')),
    sa.UniqueConstraint('spare_id', 'location', name=op.f('uq_spare_balances_spare_id'))
    )
    with op.batch_alter_table('spare_balances', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_spare_balances_spare_id'), ['spare_id'], unique=False)

    op.create_table('spare_equipment',
    sa.Column('spare_id', sa.Integer(), nullable=False),
    sa.Column('equipment_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['equipment_id'], ['equipment.id'], name=op.f('fk_spare_equipment_equipment_id_equipment')),
    sa.ForeignKeyConstraint(['spare_id'], ['spare_parts.id'], name=op.f('fk_spare_equipment_spare_id_spare_parts')),
    sa.PrimaryKeyConstraint('spare_id', 'equipment_id', name=op.f('pk_spare_equipment'))
    )
    op.create_table('spare_usages',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('client_id', sa.String(length=36), nullable=False),
    sa.Column('department_id', sa.Integer(), nullable=False),
    sa.Column('spare_id', sa.Integer(), nullable=False),
    sa.Column('balance_id', sa.Integer(), nullable=False),
    sa.Column('quantity', sa.Numeric(precision=18, scale=3), nullable=False),
    sa.Column('returned_qty', sa.Numeric(precision=18, scale=3), server_default='0', nullable=False),
    sa.Column('task_id', sa.Integer(), nullable=True),
    sa.Column('task_root_id', sa.Integer(), nullable=True),
    sa.Column('equipment_id', sa.Integer(), nullable=True),
    sa.Column('worker_id', sa.Integer(), nullable=True),
    sa.Column('requested_by', sa.Integer(), nullable=False),
    sa.Column('requested_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('status', sa.String(length=12), server_default='pending', nullable=False),
    sa.Column('confirmed_by', sa.Integer(), nullable=True),
    sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('note', sa.Text(), server_default='', nullable=False),
    sa.Column('active_key', sa.String(length=120), nullable=True),
    sa.CheckConstraint('quantity > 0 AND returned_qty >= 0 AND returned_qty <= quantity', name=op.f('ck_spare_usages_valid_usage')),
    sa.ForeignKeyConstraint(['balance_id'], ['spare_balances.id'], name=op.f('fk_spare_usages_balance_id_spare_balances')),
    sa.ForeignKeyConstraint(['confirmed_by'], ['users.id'], name=op.f('fk_spare_usages_confirmed_by_users')),
    sa.ForeignKeyConstraint(['department_id'], ['departments.id'], name=op.f('fk_spare_usages_department_id_departments')),
    sa.ForeignKeyConstraint(['equipment_id'], ['equipment.id'], name=op.f('fk_spare_usages_equipment_id_equipment')),
    sa.ForeignKeyConstraint(['requested_by'], ['users.id'], name=op.f('fk_spare_usages_requested_by_users')),
    sa.ForeignKeyConstraint(['spare_id'], ['spare_parts.id'], name=op.f('fk_spare_usages_spare_id_spare_parts')),
    sa.ForeignKeyConstraint(['task_id'], ['tasks.id'], name=op.f('fk_spare_usages_task_id_tasks')),
    sa.ForeignKeyConstraint(['task_root_id'], ['tasks.id'], name=op.f('fk_spare_usages_task_root_id_tasks')),
    sa.ForeignKeyConstraint(['worker_id'], ['workers.id'], name=op.f('fk_spare_usages_worker_id_workers')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_spare_usages')),
    sa.UniqueConstraint('active_key', name=op.f('uq_spare_usages_active_key')),
    sa.UniqueConstraint('client_id', name=op.f('uq_spare_usages_client_id'))
    )
    with op.batch_alter_table('spare_usages', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_spare_usages_department_id'), ['department_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_spare_usages_equipment_id'), ['equipment_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_spare_usages_spare_id'), ['spare_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_spare_usages_status'), ['status'], unique=False)
        batch_op.create_index(batch_op.f('ix_spare_usages_task_id'), ['task_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_spare_usages_task_root_id'), ['task_root_id'], unique=False)

    op.create_table('spare_movements',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('client_id', sa.String(length=100), nullable=False),
    sa.Column('group_id', sa.String(length=100), nullable=False),
    sa.Column('department_id', sa.Integer(), nullable=False),
    sa.Column('spare_id', sa.Integer(), nullable=False),
    sa.Column('balance_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('quantity', sa.Numeric(precision=18, scale=3), nullable=False),
    sa.Column('before_qty', sa.Numeric(precision=18, scale=3), nullable=False),
    sa.Column('after_qty', sa.Numeric(precision=18, scale=3), nullable=False),
    sa.Column('usage_id', sa.Integer(), nullable=True),
    sa.Column('task_id', sa.Integer(), nullable=True),
    sa.Column('equipment_id', sa.Integer(), nullable=True),
    sa.Column('worker_id', sa.Integer(), nullable=True),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('note', sa.Text(), server_default='', nullable=False),
    sa.Column('source_movement_id', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['balance_id'], ['spare_balances.id'], name=op.f('fk_spare_movements_balance_id_spare_balances')),
    sa.ForeignKeyConstraint(['department_id'], ['departments.id'], name=op.f('fk_spare_movements_department_id_departments')),
    sa.ForeignKeyConstraint(['equipment_id'], ['equipment.id'], name=op.f('fk_spare_movements_equipment_id_equipment')),
    sa.ForeignKeyConstraint(['source_movement_id'], ['spare_movements.id'], name=op.f('fk_spare_movements_source_movement_id_spare_movements')),
    sa.ForeignKeyConstraint(['spare_id'], ['spare_parts.id'], name=op.f('fk_spare_movements_spare_id_spare_parts')),
    sa.ForeignKeyConstraint(['task_id'], ['tasks.id'], name=op.f('fk_spare_movements_task_id_tasks')),
    sa.ForeignKeyConstraint(['usage_id'], ['spare_usages.id'], name=op.f('fk_spare_movements_usage_id_spare_usages')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_spare_movements_user_id_users')),
    sa.ForeignKeyConstraint(['worker_id'], ['workers.id'], name=op.f('fk_spare_movements_worker_id_workers')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_spare_movements')),
    sa.UniqueConstraint('client_id', name=op.f('uq_spare_movements_client_id')),
    sa.UniqueConstraint('source_movement_id', name=op.f('uq_spare_movements_source_movement_id'))
    )
    with op.batch_alter_table('spare_movements', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_spare_movements_department_id'), ['department_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_spare_movements_group_id'), ['group_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_spare_movements_spare_id'), ['spare_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_spare_movements_task_id'), ['task_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_spare_movements_usage_id'), ['usage_id'], unique=False)

    with op.batch_alter_table('projects', schema=None) as batch_op:
        batch_op.add_column(sa.Column('equipment_id', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_projects_equipment_id'), ['equipment_id'], unique=False)
        batch_op.create_foreign_key(batch_op.f('fk_projects_equipment_id_equipment'), 'equipment', ['equipment_id'], ['id'])


    connection = op.get_bind()
    roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("code", sa.String), sa.column("permissions", sa.JSON))
    for row in connection.execute(sa.select(roles.c.id, roles.c.code, roles.c.permissions)):
        value = row.permissions if isinstance(row.permissions, dict) else json.loads(row.permissions)
        value = dict(value)
        value.setdefault("spare.view", "dept")
        scopes = ("none", "self", "team", "dept", "all")
        inherited = max((value.get(key, "none") for key in ("task.create", "task.edit", "task.status")
                         if value.get(key, "none") in scopes), key=scopes.index, default="none")
        value.setdefault("spare.request", inherited)
        for key in ("manage", "stock", "adjust", "import_export"):
            value.setdefault("spare." + key, "dept" if row.code == "dept_admin" else "none")
        if row.code == "dept_admin":
            value["spare.request"] = "dept"
        connection.execute(roles.update().where(roles.c.id == row.id).values(permissions=value))


def downgrade():

    connection = op.get_bind()
    roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("permissions", sa.JSON))
    for row in connection.execute(sa.select(roles.c.id, roles.c.permissions)):
        value = row.permissions if isinstance(row.permissions, dict) else json.loads(row.permissions)
        value = {key: val for key, val in value.items() if not key.startswith("spare.")}
        connection.execute(roles.update().where(roles.c.id == row.id).values(permissions=value))
    with op.batch_alter_table('projects', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_projects_equipment_id_equipment'), type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_projects_equipment_id'))
        batch_op.drop_column('equipment_id')

    with op.batch_alter_table('spare_movements', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_spare_movements_usage_id'))
        batch_op.drop_index(batch_op.f('ix_spare_movements_task_id'))
        batch_op.drop_index(batch_op.f('ix_spare_movements_spare_id'))
        batch_op.drop_index(batch_op.f('ix_spare_movements_group_id'))
        batch_op.drop_index(batch_op.f('ix_spare_movements_department_id'))

    op.drop_table('spare_movements')
    with op.batch_alter_table('spare_usages', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_spare_usages_task_root_id'))
        batch_op.drop_index(batch_op.f('ix_spare_usages_task_id'))
        batch_op.drop_index(batch_op.f('ix_spare_usages_status'))
        batch_op.drop_index(batch_op.f('ix_spare_usages_spare_id'))
        batch_op.drop_index(batch_op.f('ix_spare_usages_equipment_id'))
        batch_op.drop_index(batch_op.f('ix_spare_usages_department_id'))

    op.drop_table('spare_usages')
    op.drop_table('spare_equipment')
    with op.batch_alter_table('spare_balances', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_spare_balances_spare_id'))

    op.drop_table('spare_balances')
    with op.batch_alter_table('spare_parts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_spare_parts_department_id'))

    op.drop_table('spare_parts')
    with op.batch_alter_table('spare_import_batches', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_spare_import_batches_department_id'))

    op.drop_table('spare_import_batches')
