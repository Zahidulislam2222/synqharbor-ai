"""Additive private uploads: metadata for validated files (content stays on disk)."""
import sqlalchemy as sa
from alembic import op

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None

POLICY = """
ALTER TABLE stored_files ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON stored_files
    USING (current_setting('synq.scope', true) = 'system'
           OR workspace_id IN (SELECT public.synq_visible_workspaces()))
    WITH CHECK (current_setting('synq.scope', true) = 'system'
                OR workspace_id IN (SELECT public.synq_visible_workspaces()))
"""


def upgrade() -> None:
    op.create_table('stored_files',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('workspace_id', sa.String(length=36), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('media_type', sa.String(length=60), nullable=False),
    sa.Column('size', sa.BigInteger(), nullable=False),
    sa.Column('sha256', sa.String(length=64), nullable=False),
    sa.Column('created_by', sa.String(length=36), nullable=False),
    sa.Column('created_at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('workspace_id', 'name')
    )
    op.create_index(op.f('ix_stored_files_workspace_id'), 'stored_files', ['workspace_id'], unique=False)
    if op.get_bind().dialect.name == "postgresql":
        for statement in POLICY.strip().split(";"):
            if statement.strip():
                op.execute(statement)


def downgrade() -> None:
    raise RuntimeError("Destructive downgrade is disabled; restore a verified backup")
