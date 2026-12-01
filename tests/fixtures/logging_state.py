"""Shared fixtures for tests that mutate process-wide logging state."""

import logging
from collections.abc import Iterator

import pytest


@pytest.fixture(autouse=True)
def preserve_root_logging_state() -> Iterator[None]:
    """Restore root logging handlers and level after each test."""
    root_logger = logging.getLogger()
    original_handlers = root_logger.handlers.copy()
    original_level = root_logger.level

    yield

    for handler in root_logger.handlers:
        if handler not in original_handlers:
            handler.close()
    root_logger.handlers[:] = original_handlers
    root_logger.setLevel(original_level)
