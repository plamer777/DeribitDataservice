"""Schema mapping tests for the price history model."""

from app.domain.ticker import IndexTicker
from app.infrastructure.database.models.price_history import PriceHistory


def test_ticker_column_is_derived_from_domain_enum_values() -> None:
    """The database CHECK constraint cannot drift from supported domain tickers."""
    ticker_type = PriceHistory.__table__.columns.ticker.type

    assert ticker_type.enums == [ticker.value for ticker in IndexTicker]
    assert ticker_type.native_enum is False
