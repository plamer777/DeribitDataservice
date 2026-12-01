"""
Database model for price history.
"""
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    Index,
    Numeric,
    String,
)
from sqlmodel import Field

from app.infrastructure.database.models.base import BaseDBModel


class PriceHistory(BaseDBModel, table=True):
    """Historical index price for a cryptocurrency ticker."""

    __tablename__ = "price_history"

    __table_args__ = (
        CheckConstraint(
            "ticker IN ('btc_usd', 'eth_usd')",
            name="ck_price_history_ticker",
        ),
        Index(
            "uq_price_history_ticker_timestamp",
            "ticker",
            "timestamp",
            unique=True,
        ),
    )

    ticker: str = Field(
        sa_column=Column(
            String(16),
            nullable=False,
        ),
    )

    price: Decimal = Field(
        sa_column=Column(
            Numeric(28, 12),
            nullable=False,
        ),
    )

    timestamp: int = Field(
        sa_column=Column(
            BigInteger,
            nullable=False,
        ),
        description="Unix timestamp in seconds",
    )
