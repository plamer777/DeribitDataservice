"""Normalization of ticker input accepted by application use cases."""

from collections.abc import Sequence

from app.application.exceptions import UnsupportedPriceTickerError
from app.domain.ticker import IndexTicker


class IndexTickerNormalizer:
    """Convert external ticker values into the supported domain set."""

    def normalize_many(
        self,
        tickers: Sequence[IndexTicker | str] | None,
    ) -> tuple[IndexTicker, ...]:
        """Normalize a batch, defaulting to all tickers and preserving first-seen order."""
        raw_tickers = tuple(IndexTicker) if tickers is None else tuple(tickers)
        normalized = (
            ticker if isinstance(ticker, IndexTicker) else self.normalize_one(ticker)
            for ticker in raw_tickers
        )

        return tuple(dict.fromkeys(normalized))

    def normalize_one(self, ticker: IndexTicker | str) -> IndexTicker:
        """Return the domain ticker or reject unsupported input explicitly."""
        try:
            return IndexTicker(ticker)
        except ValueError as exc:
            raise UnsupportedPriceTickerError(ticker) from exc
