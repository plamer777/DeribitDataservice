"""Database model for price history."""

from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    Enum as SQLAlchemyEnum,
    Numeric,
    UniqueConstraint,
)
from sqlmodel import Field

from app.domain.ticker import IndexTicker
from app.infrastructure.database.models.base import BaseDBModel


class PriceHistory(BaseDBModel, table=True):
    """Historical index price for a cryptocurrency ticker."""

    __tablename__ = "price_history"

    __table_args__ = (
        CheckConstraint(
            "price > 0",
            name="ck_price_history_price_positive",
        ),
        UniqueConstraint(
            "ticker",
            "timestamp",
            name="uq_price_history_ticker_timestamp",
        ),
    )

    ticker: IndexTicker = Field(
        sa_column=Column(
            SQLAlchemyEnum(
                IndexTicker,
                values_callable=lambda tickers: [ticker.value for ticker in tickers],
                native_enum=False,
                create_constraint=True,
                name="ck_price_history_ticker",
            ),
            nullable=False,
        ),
    )

    price: Decimal = Field(
        sa_column=Column(
            Numeric(28, 12),
            nullable=False,
        ),
        description="Price in USD",
        gt=0,
    )

    timestamp: int = Field(
        sa_column=Column(
            BigInteger,
            nullable=False,
        ),
        description="Unix timestamp in seconds",
    )
