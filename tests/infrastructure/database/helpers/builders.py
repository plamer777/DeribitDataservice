"""Builders for database integration test records."""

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
