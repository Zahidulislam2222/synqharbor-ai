"""Additive session details for the account's session list: start time and a short client label."""
import sqlalchemy as sa
from alembic import op

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('login_sessions') as batch:
        batch.add_column(sa.Column('created_at', sa.BigInteger(), nullable=True))
        batch.add_column(sa.Column('client', sa.String(length=120), nullable=True))


def downgrade() -> None:
    raise RuntimeError("Destructive downgrade is disabled; restore a verified backup")
