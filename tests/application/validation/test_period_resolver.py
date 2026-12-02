"""Tests for resolving human-readable period boundaries."""

from datetime import UTC, datetime

import pytest

from app.application.exceptions import InvalidPricePeriodError
from app.application.validation.period import PeriodBoundary, PeriodResolver
from tests.application.validation.helpers.data import DAY_END, DAY_START


@pytest.mark.parametrize(
    "boundary",
    ["2024-05-01", "20240501", DAY_START.date()],
)
def test_date_boundary_expands_to_the_whole_day(
    boundary: PeriodBoundary,
) -> None:
    """A date without a time covers 00:00:00 through 23:59:59 UTC."""
    start_timestamp, end_timestamp = PeriodResolver().resolve(start=boundary, end=boundary)

    assert start_timestamp == int(DAY_START.timestamp())
    assert end_timestamp == int(DAY_END.timestamp())


def test_date_start_and_datetime_end_keep_their_own_semantics() -> None:
    """The start date opens at midnight while an explicit end stays exact."""
    end = datetime(2024, 5, 1, 12, 0, 0, tzinfo=UTC)

    start_timestamp, end_timestamp = PeriodResolver().resolve(
        start="2024-05-01",
        end=end,
    )

    assert start_timestamp == int(DAY_START.timestamp())
    assert end_timestamp == int(end.timestamp())


def test_equivalent_date_spellings_resolve_to_the_same_range() -> None:
    """Extended, basic and object date forms describe one identical range."""
    resolver = PeriodResolver()
    expected = resolver.resolve(start="2024-05-01", end="2024-05-01")

    assert resolver.resolve(start="20240501", end="20240501") == expected
    assert resolver.resolve(start=DAY_START.date(), end=DAY_START.date()) == expected


def test_inverted_date_boundaries_are_rejected() -> None:
    """An end date before the start date is not a valid inclusive period."""
    with pytest.raises(InvalidPricePeriodError):
        PeriodResolver().resolve(start="2024-05-02", end="2024-05-01")


def test_numeric_string_boundaries_are_unix_seconds() -> None:
    """HTTP query values with 9+ digits are parsed as UNIX seconds."""
    start_timestamp, end_timestamp = PeriodResolver().resolve(
        start="1714521600",
        end="1714525199",
    )

    assert start_timestamp == int(DAY_START.timestamp())
    assert end_timestamp == int(DAY_START.timestamp()) + 3599
