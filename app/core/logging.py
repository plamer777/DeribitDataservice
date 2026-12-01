"""Process-wide console logging configuration."""

import logging
import sys

from app.core.exceptions.logging import UnknownLogLevelError


def configure_logging(level: str) -> None:
    """Configure the root console logger without duplicating handlers.

    Args:
        level: Standard logging level name, such as `INFO` or `DEBUG`.

    Raises:
        ValueError: If `level` is not a standard logging level name.
    """
    level_name = level.upper()
    level_names = logging.getLevelNamesMapping()
    if level_name not in level_names:
        raise UnknownLogLevelError(level)

    numeric_level = level_names[level_name]
    root_logger = logging.getLogger()
    handler_name = "deribit-console"
    console_handler = next(
        (
            handler
            for handler in root_logger.handlers
            if handler.get_name() == handler_name
        ),
        None,
    )

    if console_handler is None:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.set_name(handler_name)
        root_logger.addHandler(console_handler)

    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s [%(name)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ),
    )
    root_logger.setLevel(numeric_level)
