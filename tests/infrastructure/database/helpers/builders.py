"""Builders for database integration test records."""

from collections.abc import Sequence
from decimal import Decimal

from app.domain.ticker import IndexTicker
from app.infrastructure.database.models.price_history import PriceHistory


def build_price_history(
    *,
    ticker: IndexTicker = IndexTicker.BTC_USD,
    price: Decimal = Decimal("1000.1"),
    timestamp: int,
) -> PriceHistory:
    """Build a valid price history record with explicit observable values."""
    return PriceHistory(
        ticker=ticker,
        price=price,
        timestamp=timestamp,
    )


def build_price_history_series(
    ticker: IndexTicker,
    points: Sequence[tuple[int, Decimal]],
) -> list[PriceHistory]:
    """Build a series of valid records from (timestamp, price) pairs."""
    return [
        build_price_history(ticker=ticker, price=price, timestamp=timestamp)
        for timestamp, price in points
    ]
