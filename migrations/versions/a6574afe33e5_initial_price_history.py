"""initial price history

Revision ID: a6574afe33e5
Revises:
Create Date: 2026-12-01 17:07:44.197907

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a6574afe33e5"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "price_history",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column(
            "ticker",
            sa.Enum(
                "btc_usd",
                "eth_usd",
                name="ck_price_history_ticker",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("price", sa.Numeric(precision=28, scale=12), nullable=False),
        sa.Column("timestamp", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("price > 0", name="ck_price_history_price_positive"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ticker", "timestamp", name="uq_price_history_ticker_timestamp"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("price_history")
