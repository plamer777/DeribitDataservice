"""Celery application and schedule configuration for market data collection."""

from pathlib import Path

from celery import Celery
from celery.schedules import schedule
from celery.signals import setup_logging

from app.core.logging import configure_logging
from app.core.settings import get_settings

settings = get_settings()

celery_app = Celery(
    "market_data_collector",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.tasks.market_data",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_ignore_result=True,
    beat_schedule_filename=str(Path.home() / "celerybeat-schedule"),
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    beat_schedule={
        "collect-market-prices-every-minute": {
            "task": "market_data.collect_prices",
            "schedule": schedule(run_every=settings.COLLECTION_INTERVAL_SECONDS),
        },
    },
)


@setup_logging.connect
def configure_celery_logging(**_kwargs: object) -> None:
    """Configure project console logging instead of Celery's default setup.

    Celery passes its CLI logging arguments to this receiver, but they are
    intentionally ignored: Celery cannot distinguish an explicit CLI default
    from the built-in fallback, so `Settings.LOG_LEVEL` remains the single
    source of truth.

    Args:
        _kwargs: Celery logging signal arguments unused by this receiver.
    """
    configure_logging(settings.LOG_LEVEL)
