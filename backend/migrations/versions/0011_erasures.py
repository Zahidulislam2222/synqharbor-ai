"""Additive erasure records: source erased_at and a tenant-isolated erasures table."""
import sqlalchemy as sa
from alembic import op

revision = '0011'
down_revision = '0010'
branch_labels = None
depends_on = None

POLICY = """
ALTER TABLE erasures ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON erasures
    USING (current_setting('synq.scope', true) = 'system'
           OR workspace_id IN (SELECT public.synq_visible_workspaces()))
    WITH CHECK (current_setting('synq.scope', true) = 'system'
                OR workspace_id IN (SELECT public.synq_visible_workspaces()))
"""


def upgrade() -> None:
    postgres = op.get_bind().dialect.name == "postgresql"
    if postgres:
        op.execute("SET LOCAL lock_timeout = '5s'")
    op.add_column('knowledge_sources', sa.Column('erased_at', sa.BigInteger(), nullable=True))
    op.create_table('erasures',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('workspace_id', sa.String(length=36), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('object_id', sa.String(length=36), nullable=False),
    sa.Column('actor_id', sa.String(length=36), nullable=True),
    sa.Column('erased_at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_erasures_workspace_id'), 'erasures', ['workspace_id'], unique=False)
    op.create_index(op.f('ix_erasures_object_id'), 'erasures', ['object_id'], unique=False)
    if postgres:
        for statement in POLICY.strip().split(";"):
            if statement.strip():
                op.execute(statement)


def downgrade() -> None:
    raise RuntimeError("Destructive downgrade is disabled; restore a verified backup")
