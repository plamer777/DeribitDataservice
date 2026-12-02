"""Task-level logging of a collection run outcome."""

import logging

from app.schemas.collection import PriceCollectionReport


class CollectionTaskReporter:
    """Write task lifecycle and outcome logs for one collection run.

    Per-ticker and per-run details are already logged by the application
    `CollectionReporter`; this writer adds only the worker-level boundaries, so
    the Celery task stays a thin entry point.
    """

    def __init__(self, logger: logging.Logger | None = None) -> None:
        """Store the logger used for task-level reporting.

        Args:
            logger: Target logger; the module logger is used when omitted.
        """
        self._logger = logger or logging.getLogger(__name__)

    def log_started(self) -> None:
        """Log that the worker started a collection run."""
        self._logger.info("price collection task started")

    def log_finished(self, report: PriceCollectionReport) -> None:
        """Log the final task outcome derived from the collection report."""
        if report.failures:
            retryable_count = sum(1 for failure in report.failures if failure.retryable)
            self._logger.warning(
                "price collection task finished with failures: failed=%d retryable=%d",
                report.failed_count,
                retryable_count,
            )
            return

        self._logger.info(
            "price collection task finished: saved=%d duplicates=%d",
            report.saved_count,
            report.duplicate_count,
        )
