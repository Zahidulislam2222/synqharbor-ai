"""Additive mentions: members named in messages they can see, with read state."""
import sqlalchemy as sa
from alembic import op

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None

POLICY = """
ALTER TABLE mentions ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON mentions
    USING (current_setting('synq.scope', true) = 'system'
           OR workspace_id IN (SELECT public.synq_visible_workspaces()))
    WITH CHECK (current_setting('synq.scope', true) = 'system'
                OR workspace_id IN (SELECT public.synq_visible_workspaces()))
"""


def upgrade() -> None:
    op.create_table('mentions',
    sa.Column('message_id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('workspace_id', sa.String(length=36), nullable=False),
    sa.Column('read', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['message_id'], ['messages.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('message_id', 'user_id')
    )
    op.create_index(op.f('ix_mentions_workspace_id'), 'mentions', ['workspace_id'], unique=False)
    op.create_index('ix_mentions_user_unread', 'mentions', ['user_id', 'workspace_id', 'read'], unique=False)
    if op.get_bind().dialect.name == "postgresql":
        for statement in POLICY.strip().split(";"):
            if statement.strip():
                op.execute(statement)


def downgrade() -> None:
    raise RuntimeError("Destructive downgrade is disabled; restore a verified backup")
