"""Additive GitHub connector state: webhook delivery dedupe and pull-request review status."""
import sqlalchemy as sa
from alembic import op

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Metadata-only column additions (nullable, no default): no table rewrite.
    if op.get_bind().dialect.name == "postgresql":
        op.execute("SET LOCAL lock_timeout = '5s'")
    op.add_column('release_intents', sa.Column('external_status', sa.String(length=20), nullable=True))
    op.add_column('release_intents', sa.Column('external_updated_at', sa.BigInteger(), nullable=True))
    # Not workspace data: only delivery ids and event names, read by the webhook route.
    op.create_table('github_deliveries',
    sa.Column('delivery_id', sa.String(length=64), nullable=False),
    sa.Column('event', sa.String(length=40), nullable=False),
    sa.Column('received_at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('delivery_id')
    )
    op.create_index(op.f('ix_github_deliveries_received_at'), 'github_deliveries', ['received_at'], unique=False)


def downgrade() -> None:
    raise RuntimeError("Destructive downgrade is disabled; restore a verified backup")
