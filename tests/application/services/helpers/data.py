"""Shared deterministic data for application service tests."""

from datetime import UTC, datetime

COLLECTION_TIMESTAMP = 1_700_100_000

PERIOD_START = datetime(2024, 5, 1, tzinfo=UTC)
PERIOD_END = datetime(2024, 5, 1, 1, tzinfo=UTC)
