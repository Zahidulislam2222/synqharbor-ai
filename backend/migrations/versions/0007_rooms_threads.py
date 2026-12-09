"""Additive rooms (channels and direct conversations) and one-level message threads."""
import sqlalchemy as sa
from alembic import op

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None

POLICIES = """
DO $$
DECLARE target text;
BEGIN
    FOREACH target IN ARRAY ARRAY['rooms', 'room_members']
    LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', target);
        EXECUTE format('CREATE POLICY tenant_isolation ON %I '
            'USING (current_setting(''synq.scope'', true) = ''system'' '
            'OR workspace_id IN (SELECT public.synq_visible_workspaces())) '
            'WITH CHECK (current_setting(''synq.scope'', true) = ''system'' '
            'OR workspace_id IN (SELECT public.synq_visible_workspaces()))', target);
    END LOOP;
END
$$
"""


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        # Adding columns to messages takes a brief exclusive lock; fail fast instead of queueing.
        op.execute("SET LOCAL lock_timeout = '5s'")
    op.create_table('rooms',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('workspace_id', sa.String(length=36), nullable=False),
    sa.Column('kind', sa.String(length=10), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=True),
    sa.Column('direct_key', sa.String(length=80), nullable=True),
    sa.Column('created_by', sa.String(length=36), nullable=False),
    sa.Column('created_at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('workspace_id', 'direct_key')
    )
    op.create_index(op.f('ix_rooms_workspace_id'), 'rooms', ['workspace_id'], unique=False)
    op.create_table('room_members',
    sa.Column('room_id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('workspace_id', sa.String(length=36), nullable=False),
    sa.ForeignKeyConstraint(['room_id'], ['rooms.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('room_id', 'user_id')
    )
    op.create_index(op.f('ix_room_members_user_id'), 'room_members', ['user_id'], unique=False)
    op.create_index(op.f('ix_room_members_workspace_id'), 'room_members', ['workspace_id'], unique=False)
    with op.batch_alter_table('messages') as batch:
        batch.add_column(sa.Column('room_id', sa.String(length=36), nullable=True))
        batch.add_column(sa.Column('parent_id', sa.String(length=36), nullable=True))
        batch.create_foreign_key('fk_messages_room_id_rooms', 'rooms', ['room_id'], ['id'], ondelete='CASCADE')
        batch.create_foreign_key('fk_messages_parent_id_messages', 'messages', ['parent_id'], ['id'])
        batch.create_index('ix_messages_room_id', ['room_id'], unique=False)
        batch.create_index('ix_messages_parent_id', ['parent_id'], unique=False)
    if op.get_bind().dialect.name == "postgresql":
        op.execute(POLICIES)


def downgrade() -> None:
    raise RuntimeError("Destructive downgrade is disabled; restore a verified backup")
