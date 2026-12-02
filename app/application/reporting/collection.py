"""Reporting of collection outcomes: failure metadata and operational logs."""

import logging

from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError, SQLAlchemyError

from app.domain.ticker import IndexTicker
from app.infrastructure.database.models.price_history import PriceHistory
from app.infrastructure.deribit.exceptions import DeribitError, DeribitUnavailableError
from app.schemas.collection import PriceCollectionFailure, PriceCollectionReport


class CollectionReporter:
    """Translate collection outcomes into report entries and log records."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        """Store the logger used for per-ticker and per-run reporting.

        Args:
            logger: Target logger; the module logger is used when omitted.
        """
        self._logger = logger or logging.getLogger(__name__)

    def build_failure(
        self,
        ticker: IndexTicker,
        exc: DeribitError | SQLAlchemyError,
    ) -> PriceCollectionFailure:
        """Convert an expected integration/persistence error into report metadata."""
        retryable_transport = isinstance(exc, DeribitUnavailableError)
        retryable_database = isinstance(exc, (OperationalError, InterfaceError))

        detail = str(exc)
        if isinstance(exc, DBAPIError) and exc.orig is not None:
            detail = str(exc.orig)

        return PriceCollectionFailure(
            ticker=ticker,
            error_type=type(exc).__name__,
            detail=detail,
            retryable=retryable_transport or retryable_database,
        )

    def log_collected(self, record: PriceHistory, *, inserted: bool, duration: float) -> None:
        """Log one successfully persisted observation."""
        self._logger.info(
            "price collected: ticker=%s price=%s timestamp=%d inserted=%s duration=%.3fs",
            record.ticker.value,
            record.price,
            record.timestamp,
            inserted,
            duration,
        )

    def log_failure(self, failure: PriceCollectionFailure, *, duration: float) -> None:
        """Log one ticker failure with its classified metadata."""
        self._logger.warning(
            "price collection failed: ticker=%s error_type=%s detail=%s duration=%.3fs",
            failure.ticker.value,
            failure.error_type,
            failure.detail,
            duration,
        )

    def log_summary(self, report: PriceCollectionReport) -> None:
        """Log the aggregated outcome of a collection run."""
        self._logger.info(
            "price collection finished: requested=%d fetched=%d saved=%d duplicates=%d failed=%d",
            report.requested_count,
            report.fetched_count,
            report.saved_count,
            report.duplicate_count,
            report.failed_count,
        )
