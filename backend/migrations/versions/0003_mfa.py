"""Additive multi-factor sign-in: encrypted TOTP secrets, pending sessions, recovery codes."""
import sqlalchemy as sa
from alembic import op

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('users') as batch:
        batch.add_column(sa.Column('mfa_secret', sa.Text(), nullable=True))
        batch.add_column(sa.Column('mfa_enabled_at', sa.BigInteger(), nullable=True))
        batch.add_column(sa.Column('mfa_last_step', sa.BigInteger(), nullable=True))
        batch.add_column(sa.Column('mfa_failures', sa.Integer(), nullable=False, server_default='0'))
    with op.batch_alter_table('login_sessions') as batch:
        batch.add_column(sa.Column('pending_user_id', sa.String(length=36), nullable=True))
        batch.create_foreign_key('fk_login_sessions_pending_user_id_users', 'users',
                                 ['pending_user_id'], ['id'])
        batch.create_index('ix_login_sessions_pending_user_id', ['pending_user_id'], unique=False)
    op.create_table('mfa_recovery_codes',
    sa.Column('code_hash', sa.String(length=64), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('used_at', sa.BigInteger(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('code_hash')
    )
    op.create_index(op.f('ix_mfa_recovery_codes_user_id'), 'mfa_recovery_codes', ['user_id'], unique=False)


def downgrade() -> None:
    raise RuntimeError("Destructive downgrade is disabled; restore a verified backup")
