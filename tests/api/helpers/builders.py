"""Builders for API test data."""

from datetime import datetime


def unix_seconds(moment: datetime) -> int:
    """Convert an aware datetime into UNIX seconds."""
    return int(moment.timestamp())
