"""Parsing of inline callback data."""

from app.bots.telegram.exceptions import StaleCallbackError


def parse_callback_timestamp(raw: str) -> int:
    """Parse a non-negative UNIX timestamp from callback data."""
    try:
        value = int(raw)
    except ValueError as exc:
        raise StaleCallbackError from exc
    if value < 0:
        raise StaleCallbackError
    return value
