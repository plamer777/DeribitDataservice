"""Tests for process-wide logging configuration."""

import logging

import pytest

from app.core.logging import configure_logging


def test_configure_logging_writes_info_record_to_console(capsys: pytest.CaptureFixture[str]) -> None:
    """Configured INFO logging is visible through the managed console handler."""
    root_logger = logging.getLogger()
    root_logger.handlers.clear()

    configure_logging("INFO")
    logging.getLogger("tests.core.logging").info("configured logging smoke")

    captured = capsys.readouterr()
    assert "INFO [tests.core.logging] configured logging smoke" in captured.out


def test_configure_logging_reuses_console_handler_and_updates_level() -> None:
    """Repeated configuration does not duplicate handlers or pin the old level."""
    root_logger = logging.getLogger()

    configure_logging("INFO")
    handlers_after_first_call = root_logger.handlers.copy()
    configure_logging("DEBUG")

    assert root_logger.handlers == handlers_after_first_call
    assert root_logger.level == logging.DEBUG


def test_configure_logging_rejects_unknown_level_without_mutating_root() -> None:
    """An invalid configured level fails before changing root logging state."""
    root_logger = logging.getLogger()
    original_handlers = root_logger.handlers.copy()
    original_level = root_logger.level

    with pytest.raises(ValueError, match="Unknown log level"):
        configure_logging("LOUD")

    assert root_logger.handlers == original_handlers
    assert root_logger.level == original_level
