"""Tests for the market data collection Celery task."""

import logging

import pytest

from app.workers.tasks import market_data
from tests.workers.helpers.collection import build_runner_double
from tests.workers.helpers.reports import build_failure, build_report


def test_collect_prices_returns_serialized_report(monkeypatch: pytest.MonkeyPatch) -> None:
    """A successful run returns a JSON-ready report."""
    report = build_report(saved=2, duplicates=1)
    monkeypatch.setattr(market_data, "CollectionRunner", lambda: build_runner_double(report))

    result = market_data.collect_prices.apply().get()

    assert result == report.model_dump(mode="json")


def test_collect_prices_reports_failures_without_task_level_retry(
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Transient and permanent failures are reported, not retried by the task."""
    report = build_report(failures=(build_failure(retryable=True), build_failure(retryable=False)))
    monkeypatch.setattr(market_data, "CollectionRunner", lambda: build_runner_double(report))

    with caplog.at_level(logging.WARNING, logger="app.workers.tasks.collection.reporting"):
        result = market_data.collect_prices.apply().get()

    assert len(result["failures"]) == 2
    assert "price collection task finished with failures: failed=2 retryable=1" in caplog.text
