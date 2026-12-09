"""Additive transactional outbox for live workspace updates, tenant-isolated like other workspace tables."""
import sqlalchemy as sa
from alembic import op

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None

POLICY = """
ALTER TABLE workspace_events ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON workspace_events
    USING (current_setting('synq.scope', true) = 'system'
           OR workspace_id IN (SELECT public.synq_visible_workspaces()))
    WITH CHECK (current_setting('synq.scope', true) = 'system'
                OR workspace_id IN (SELECT public.synq_visible_workspaces()))
"""


def upgrade() -> None:
    op.create_table('workspace_events',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('workspace_id', sa.String(length=36), nullable=False),
    sa.Column('kind', sa.String(length=40), nullable=False),
    sa.Column('created_at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_workspace_events_workspace_id'), 'workspace_events', ['workspace_id'], unique=False)
    op.create_index(op.f('ix_workspace_events_created_at'), 'workspace_events', ['created_at'], unique=False)
    if op.get_bind().dialect.name == "postgresql":
        op.execute(POLICY)


def downgrade() -> None:
    raise RuntimeError("Destructive downgrade is disabled; restore a verified backup")
