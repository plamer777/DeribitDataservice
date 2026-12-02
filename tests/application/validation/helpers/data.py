"""Shared deterministic data for period resolution tests."""

from datetime import UTC, datetime

DAY_START = datetime(2024, 5, 1, tzinfo=UTC)
DAY_END = datetime(2024, 5, 1, 23, 59, 59, tzinfo=UTC)
