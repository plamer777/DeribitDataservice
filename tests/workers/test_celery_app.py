"""Tests for Celery logging bootstrap integration."""

import logging

import pytest

from app.workers import celery_app as celery_module
from app.workers.celery_app import configure_celery_logging


def test_celery_logging_receiver_uses_settings_level(monkeypatch: pytest.MonkeyPatch) -> None:
    """Celery logging arguments do not override the configured application level."""
    monkeypatch.setattr(celery_module.settings, "LOG_LEVEL", "DEBUG")

    configure_celery_logging(loglevel=logging.CRITICAL)

    assert logging.getLogger().level == logging.DEBUG


def test_beat_schedule_collects_prices_at_configured_interval() -> None:
    """Beat schedules the collection task using the runtime interval setting."""
    entry = celery_module.celery_app.conf.beat_schedule["collect-market-prices-every-minute"]

    assert entry["task"] == "market_data.collect_prices"
    assert entry["schedule"].run_every.total_seconds() == (
        celery_module.settings.COLLECTION_INTERVAL_SECONDS
    )
