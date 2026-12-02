"""Integration tests for the price query application service."""

from decimal import Decimal
from typing import cast

import pytest

from app.application.exceptions import (
    InvalidPriceLimitError,
    InvalidPriceOffsetError,
    InvalidPricePeriodError,
    InvalidPricePeriodFormatError,
    UnsupportedPriceTickerError,
)
from app.application.validation.period import PeriodBoundary
from app.domain.ticker import IndexTicker
from app.infrastructure.database.engine.factory import PersistenceFactory
from app.infrastructure.database.repositories.price_repo import PriceRepository
from tests.application.services.helpers.builders import build_query_service
from tests.application.services.helpers.data import PERIOD_END, PERIOD_START
from tests.infrastructure.database.fixtures.database import SeedPriceHistory
from tests.infrastructure.database.helpers.builders import build_price_history


async def test_get_latest_returns_newest_committed_record(
    seed_price_history: SeedPriceHistory,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Latest reads observe committed data and accept normalized string tickers."""
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("100.1"),
                timestamp=100,
            ),
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("300.3"),
                timestamp=300,
            ),
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("200.2"),
                timestamp=200,
            ),
        ]
    )
    service = build_query_service(price_repository, persistence_factory)

    latest = await service.get_latest("btc_usd")

    assert latest is not None
    assert latest.price == Decimal("300.3")
    assert latest.timestamp == 300


async def test_get_history_returns_stable_paginated_window(
    seed_price_history: SeedPriceHistory,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """History reads preserve timestamp-descending order with limit and offset."""
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.ETH_USD,
                price=Decimal("2000.1"),
                timestamp=timestamp,
            )
            for timestamp in (100, 200, 300, 400)
        ]
    )
    service = build_query_service(price_repository, persistence_factory)

    records = await service.get_history(IndexTicker.ETH_USD, limit=2, offset=1)

    assert [record.timestamp for record in records] == [300, 200]


async def test_period_queries_use_inclusive_range_and_provide_totals(
    seed_price_history: SeedPriceHistory,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """ISO boundaries resolve to an inclusive UTC range that also counts rows."""
    start_timestamp = int(PERIOD_START.timestamp())
    end_timestamp = int(PERIOD_END.timestamp())
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("1000.1"),
                timestamp=timestamp,
            )
            for timestamp in (
                start_timestamp - 1,
                start_timestamp,
                start_timestamp + 1500,
                end_timestamp - 1,
                end_timestamp,
            )
        ]
    )
    service = build_query_service(price_repository, persistence_factory)

    records = await service.get_by_period(
        IndexTicker.BTC_USD,
        start="2024-05-01",
        end="2024-05-01T01:00:00Z",
        limit=10,
        offset=0,
    )

    assert [record.timestamp for record in records] == [
        end_timestamp,
        end_timestamp - 1,
        start_timestamp + 1500,
        start_timestamp,
    ]
    assert await service.count_history(IndexTicker.BTC_USD) == 5
    assert (
        await service.count_by_period(
            IndexTicker.BTC_USD,
            start="2024-05-01T00:00:00Z",
            end="2024-05-01 01:00:00",
        )
        == 4
    )


@pytest.mark.parametrize(
    "boundary",
    [
        "2024-05-01",
        "2024-05-01T00:00:00",
        "2024-05-01 00:00:00",
        "2024-05-01T00:00:00Z",
        "2024-05-01T00:00:00z",
        "2024-05-01T03:00:00+03:00",
        "20240501T000000",
        PERIOD_START,
        PERIOD_START.date(),
    ],
)
async def test_period_boundaries_accept_equivalent_iso_forms(
    boundary: PeriodBoundary,
    seed_price_history: SeedPriceHistory,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Every supported spelling of the same instant selects the same rows."""
    start_timestamp = int(PERIOD_START.timestamp())
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("1000.1"),
                timestamp=start_timestamp,
            )
        ]
    )
    service = build_query_service(price_repository, persistence_factory)

    records = await service.get_by_period(
        IndexTicker.BTC_USD,
        start=boundary,
        end="2024-05-02",
        limit=10,
        offset=0,
    )

    assert [record.timestamp for record in records] == [start_timestamp]


async def test_period_boundaries_accept_unix_timestamps(
    seed_price_history: SeedPriceHistory,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Raw UNIX seconds remain supported for machine-generated boundaries."""
    start_timestamp = int(PERIOD_START.timestamp())
    end_timestamp = float(PERIOD_END.timestamp())
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("1000.1"),
                timestamp=start_timestamp,
            )
        ]
    )
    service = build_query_service(price_repository, persistence_factory)

    records = await service.get_by_period(
        IndexTicker.BTC_USD,
        start=start_timestamp,
        end=end_timestamp,
        limit=10,
        offset=0,
    )

    assert [record.timestamp for record in records] == [start_timestamp]


async def test_get_latest_returns_none_when_ticker_has_no_records(
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """A missing latest observation is a legitimate empty result, not an error."""
    service = build_query_service(price_repository, persistence_factory)

    assert await service.get_latest(IndexTicker.BTC_USD) is None


@pytest.mark.parametrize(
    "ticker",
    ["btc_usd", "BTC_USD", " Btc_Usd ", IndexTicker.BTC_USD],
)
async def test_get_latest_accepts_case_and_whitespace_insensitive_tickers(
    ticker: IndexTicker | str,
    seed_price_history: SeedPriceHistory,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Ticker input resolves to the domain member regardless of spelling."""
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("100.1"),
                timestamp=100,
            )
        ]
    )
    service = build_query_service(price_repository, persistence_factory)

    latest = await service.get_latest(ticker)

    assert latest is not None
    assert latest.ticker == IndexTicker.BTC_USD


@pytest.mark.parametrize("ticker", ["xau_usd", cast(IndexTicker | str, 1)])
async def test_query_service_rejects_unsupported_ticker(
    ticker: IndexTicker | str,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Unsupported ticker values fail before any repository query."""
    service = build_query_service(price_repository, persistence_factory)

    with pytest.raises(UnsupportedPriceTickerError):
        await service.get_latest(ticker)


@pytest.mark.parametrize(
    ("limit", "offset", "error_type"),
    [
        (0, 0, InvalidPriceLimitError),
        (-1, 0, InvalidPriceLimitError),
        (1, -1, InvalidPriceOffsetError),
    ],
)
async def test_query_service_rejects_invalid_pagination(
    limit: int,
    offset: int,
    error_type: type[Exception],
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Pagination must be bounded and deterministic before reaching SQL."""
    service = build_query_service(price_repository, persistence_factory)

    with pytest.raises(error_type):
        await service.get_history(IndexTicker.BTC_USD, limit=limit, offset=offset)


async def test_equal_date_boundaries_select_the_whole_day(
    seed_price_history: SeedPriceHistory,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Two equal dates cover 00:00:00 through 23:59:59 and exclude the next day."""
    day_start = int(PERIOD_START.timestamp())
    day_end = day_start + 86_399
    next_day_start = day_start + 86_400
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("1000.1"),
                timestamp=timestamp,
            )
            for timestamp in (day_start, day_start + 43_200, day_end, next_day_start)
        ]
    )
    service = build_query_service(price_repository, persistence_factory)

    records = await service.get_by_period(
        IndexTicker.BTC_USD,
        start="2024-05-01",
        end="2024-05-01",
        limit=10,
        offset=0,
    )

    assert [record.timestamp for record in records] == [day_end, day_start + 43_200, day_start]
    assert (
        await service.count_by_period(
            IndexTicker.BTC_USD,
            start="2024-05-01",
            end="2024-05-01",
        )
        == 3
    )


async def test_date_object_end_boundary_covers_the_whole_day(
    seed_price_history: SeedPriceHistory,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """A `date` end boundary is expanded to 23:59:59 of that day."""
    day_start = int(PERIOD_START.timestamp())
    day_end = day_start + 86_399
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("1000.1"),
                timestamp=timestamp,
            )
            for timestamp in (day_end, day_end + 1)
        ]
    )
    service = build_query_service(price_repository, persistence_factory)

    records = await service.get_by_period(
        IndexTicker.BTC_USD,
        start=PERIOD_START,
        end=PERIOD_START.date(),
        limit=10,
        offset=0,
    )

    assert [record.timestamp for record in records] == [day_end]


async def test_datetime_end_boundary_is_an_inclusive_instant(
    seed_price_history: SeedPriceHistory,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """An explicit datetime end includes exactly that second."""
    end_timestamp = int(PERIOD_END.timestamp())
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("1000.1"),
                timestamp=timestamp,
            )
            for timestamp in (end_timestamp, end_timestamp + 1)
        ]
    )
    service = build_query_service(price_repository, persistence_factory)

    records = await service.get_by_period(
        IndexTicker.BTC_USD,
        start=PERIOD_START,
        end=PERIOD_END,
        limit=10,
        offset=0,
    )

    assert [record.timestamp for record in records] == [end_timestamp]


@pytest.mark.parametrize(
    ("start", "end"),
    [("2024-05-01T02:00:00Z", "2024-05-01T01:00:00Z")],
)
async def test_query_service_rejects_inverted_period(
    start: PeriodBoundary,
    end: PeriodBoundary,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """An inclusive period may collapse to one instant but must not be inverted."""
    service = build_query_service(price_repository, persistence_factory)

    with pytest.raises(InvalidPricePeriodError):
        await service.get_by_period(
            IndexTicker.BTC_USD,
            start=start,
            end=end,
            limit=10,
            offset=0,
        )


@pytest.mark.parametrize(
    "boundary",
    ["01.05.2024", "not-a-date", cast(PeriodBoundary, ["2024-05-01"])],
)
async def test_query_service_rejects_non_iso_period_boundary(
    boundary: PeriodBoundary,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Free text and unsupported containers are rejected as period boundaries."""
    service = build_query_service(price_repository, persistence_factory)

    with pytest.raises(InvalidPricePeriodFormatError):
        await service.count_by_period(
            IndexTicker.BTC_USD,
            start=boundary,
            end="2024-05-02",
        )
