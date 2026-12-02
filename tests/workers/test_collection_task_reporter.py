"""Tests for task-level collection reporting."""

import logging

import pytest

from app.workers.tasks.collection.reporting import CollectionTaskReporter
from tests.workers.helpers.reports import build_failure, build_report


def test_reporter_logs_task_start(caplog: pytest.LogCaptureFixture) -> None:
    """The reporter marks the worker-level start of a run."""
    with caplog.at_level(logging.INFO, logger="app.workers.tasks.collection.reporting"):
        CollectionTaskReporter().log_started()

    assert "price collection task started" in caplog.text


def test_reporter_logs_success_summary(caplog: pytest.LogCaptureFixture) -> None:
    """A run without failures reports saved and duplicate counts."""
    with caplog.at_level(logging.INFO, logger="app.workers.tasks.collection.reporting"):
        CollectionTaskReporter().log_finished(build_report(saved=2, duplicates=1))

    assert "price collection task finished: saved=2 duplicates=1" in caplog.text


def test_reporter_warns_about_failures_with_retryable_count(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Failures are summarized with how many of them are retryable."""
    report = build_report(
        failures=(build_failure(retryable=True), build_failure(retryable=False)),
    )

    with caplog.at_level(logging.WARNING, logger="app.workers.tasks.collection.reporting"):
        CollectionTaskReporter().log_finished(report)

    assert "price collection task finished with failures: failed=2 retryable=1" in caplog.text
