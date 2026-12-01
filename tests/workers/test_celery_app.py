"""Tests for Celery logging bootstrap integration."""

import logging

from app.workers.celery_app import configure_celery_logging


def test_celery_logging_receiver_prefers_cli_level() -> None:
    """An explicit Celery CLI level controls the shared logging configuration."""
    configure_celery_logging(loglevel=logging.DEBUG)

    assert logging.getLogger().level == logging.DEBUG
