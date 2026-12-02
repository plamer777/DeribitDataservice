"""Tests for the Celery-to-async collection bridge."""

from typing import Any

import pytest

from app.workers.tasks.collection.runner import CollectionRunner
from tests.workers.helpers.collection import build_container_double
from tests.workers.helpers.reports import build_report


def test_run_collects_and_closes_resources() -> None:
    """A successful run opens resources, collects, and closes them."""
    report = build_report(saved=2)
    container = build_container_double(report)
    runner = CollectionRunner(container_factory=lambda: container)

    result = runner.run()

    assert result is report
    container.start.assert_called_once_with()
    container.stop.assert_awaited_once_with()


def test_run_closes_resources_when_collection_fails() -> None:
    """Loop-bound resources are closed even when the use case raises."""
    container = build_container_double(RuntimeError("boom"))
    runner = CollectionRunner(container_factory=lambda: container)

    with pytest.raises(RuntimeError, match="boom"):
        runner.run()

    container.stop.assert_awaited_once_with()


def test_run_builds_a_fresh_container_per_invocation() -> None:
    """Repeated runs never reuse resources bound to a previous event loop."""
    containers: list[Any] = []

    def build_container() -> Any:
        container = build_container_double(build_report(saved=1))
        containers.append(container)
        return container

    runner = CollectionRunner(container_factory=build_container)
    runner.run()
    runner.run()

    assert len(containers) == 2
    for container in containers:
        container.start.assert_called_once_with()
        container.stop.assert_awaited_once_with()
