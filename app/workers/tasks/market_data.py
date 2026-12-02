"""Celery tasks for market data collection."""

from typing import Any

from app.workers.celery_app import celery_app
from app.workers.tasks.collection.reporting import CollectionTaskReporter
from app.workers.tasks.collection.runner import CollectionRunner


@celery_app.task(name="market_data.collect_prices")
def collect_prices() -> dict[str, Any]:
    """Collect and persist index prices once.

    The task is a thin entry point: transport retries belong to the Deribit
    client retry policy, persistence is idempotent by natural key, and the
    worker-level lifecycle is owned by `CollectionRunner`. Failures are
    reported in the returned summary instead of being retried at task level.

    Returns:
        JSON-serializable collection report returned by the use case.
    """
    reporter = CollectionTaskReporter()
    reporter.log_started()

    report = CollectionRunner().run()
    reporter.log_finished(report)

    return report.model_dump(mode="json")
