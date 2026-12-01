"""Celery application and schedule configuration for market data collection."""

from celery import Celery
from celery.schedules import schedule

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
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    beat_schedule={
        "collect-market-prices-every-minute": {
            "task": "market_data.collect_prices",
            "schedule": schedule(run_every=60.0),
        },
    },
)
