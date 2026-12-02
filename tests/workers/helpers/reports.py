"""Builders for scripted collection reports."""

from app.domain.ticker import IndexTicker
from app.schemas.collection import PriceCollectionFailure, PriceCollectionReport


def build_report(
    *,
    saved: int = 0,
    duplicates: int = 0,
    failures: tuple[PriceCollectionFailure, ...] = (),
) -> PriceCollectionReport:
    """Build a report whose counts are consistent with its outcomes."""
    persisted = saved + duplicates

    return PriceCollectionReport(
        requested_count=persisted + len(failures),
        fetched_count=persisted,
        saved_count=saved,
        duplicate_count=duplicates,
        failures=failures,
    )


def build_failure(*, retryable: bool) -> PriceCollectionFailure:
    """Build one failure with the requested retry classification."""
    return PriceCollectionFailure(
        ticker=IndexTicker.BTC_USD,
        error_type="DeribitUnavailableError" if retryable else "DeribitRequestError",
        detail="synthetic failure",
        retryable=retryable,
    )
