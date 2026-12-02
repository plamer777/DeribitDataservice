"""Schemas describing the outcome of a price collection run."""

from pydantic import BaseModel, ConfigDict

from app.domain.ticker import IndexTicker


class PriceCollectionFailure(BaseModel):
    """Per-ticker collection failure included in a collection report."""

    model_config = ConfigDict(frozen=True)

    ticker: IndexTicker
    error_type: str
    detail: str
    retryable: bool


class PriceCollectionReport(BaseModel):
    """Outcome of one collection run across all requested tickers.

    `saved_count` counts rows newly inserted by this run. `duplicate_count`
    counts already existing natural keys accepted as idempotent replays.
    """

    model_config = ConfigDict(frozen=True)

    requested_count: int
    fetched_count: int
    saved_count: int
    duplicate_count: int
    failures: tuple[PriceCollectionFailure, ...] = ()

    @property
    def failed_count(self) -> int:
        """Return the number of tickers that failed collection or persistence."""
        return len(self.failures)
