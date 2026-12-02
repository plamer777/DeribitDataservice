"""Integration tests for price history persistence against real PostgreSQL."""

import asyncio
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel.ext.asyncio.session import AsyncSession

from app.domain.ticker import IndexTicker
from app.infrastructure.database.engine.factory import PersistenceFactory
from app.infrastructure.database.models.price_history import PriceHistory
from app.infrastructure.database.repositories.price_repo import PriceRepository
from tests.infrastructure.database.fixtures.database import SeedPriceHistory
from tests.infrastructure.database.helpers.builders import build_price_history


async def test_create_if_absent_returns_record_with_db_generated_id_and_exact_decimal(
    db_session: AsyncSession,
    price_repository: PriceRepository,
) -> None:
    """Inserted records receive a database id and keep NUMERIC precision."""
    price = Decimal("99123.123456789012")
    record = build_price_history(
        ticker=IndexTicker.BTC_USD,
        price=price,
        timestamp=1_700_000_000,
    )

    inserted = await price_repository.create_if_absent(db_session, record)

    assert inserted is record
    assert inserted.id is not None
    assert inserted.ticker == IndexTicker.BTC_USD
    assert inserted.price == price
    assert inserted.timestamp == 1_700_000_000


async def test_explicit_commit_makes_flushed_record_visible_to_other_sessions(
    db_session: AsyncSession,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Flush stays transaction-local until the caller explicitly commits."""
    await price_repository.create_if_absent(
        db_session,
        build_price_history(
            ticker=IndexTicker.BTC_USD,
            price=Decimal("6000.1"),
            timestamp=1_700_000_200,
        ),
    )

    async with persistence_factory.sessions() as before_commit_session:
        assert (
            await price_repository.count_by_ticker(
                before_commit_session,
                IndexTicker.BTC_USD,
            )
            == 0
        )

    await db_session.commit()

    async with persistence_factory.sessions() as after_commit_session:
        assert (
            await price_repository.count_by_ticker(
                after_commit_session,
                IndexTicker.BTC_USD,
            )
            == 1
        )


async def test_duplicate_ticker_timestamp_is_rejected_by_database(
    db_session: AsyncSession,
) -> None:
    """The unique constraint prevents duplicate observations for one timestamp."""
    db_session.add(
        build_price_history(
            ticker=IndexTicker.BTC_USD,
            price=Decimal("100.5"),
            timestamp=1_700_000_001,
        )
    )
    await db_session.flush()

    db_session.add(
        build_price_history(
            ticker=IndexTicker.BTC_USD,
            price=Decimal("101.5"),
            timestamp=1_700_000_001,
        )
    )

    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_create_if_absent_returns_none_for_existing_natural_key(
    db_session: AsyncSession,
    seed_price_history: SeedPriceHistory,
    price_repository: PriceRepository,
) -> None:
    """Atomic first-write insert does not duplicate or overwrite an existing key."""
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("8000.1"),
                timestamp=1_700_000_005,
            )
        ]
    )

    inserted = await price_repository.create_if_absent(
        db_session,
        build_price_history(
            ticker=IndexTicker.BTC_USD,
            price=Decimal("8000.2"),
            timestamp=1_700_000_005,
        ),
    )

    assert inserted is None
    assert await price_repository.count_by_ticker(db_session, IndexTicker.BTC_USD) == 1
    existing = await price_repository.get_latest(db_session, IndexTicker.BTC_USD)
    assert existing is not None
    assert existing.price == Decimal("8000.1")


async def test_concurrent_create_if_absent_has_exactly_one_insert_winner(
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Concurrent first writes in independent sessions leave exactly one row."""
    timestamp = 1_700_000_006
    start_barrier = asyncio.Barrier(2)

    async def insert_one(price: Decimal) -> PriceHistory | None:
        async with persistence_factory.get_session() as session:
            await start_barrier.wait()
            inserted = await price_repository.create_if_absent(
                session,
                build_price_history(
                    ticker=IndexTicker.ETH_USD,
                    price=price,
                    timestamp=timestamp,
                ),
            )
            await session.commit()
            return inserted

    inserted_records = await asyncio.gather(
        insert_one(Decimal("9000.1")),
        insert_one(Decimal("9000.2")),
    )

    assert sum(record is not None for record in inserted_records) == 1

    async with persistence_factory.get_session() as verification_session:
        assert (
            await price_repository.count_by_ticker(
                verification_session,
                IndexTicker.ETH_USD,
            )
            == 1
        )


async def test_unknown_ticker_is_rejected_by_database_check_constraint(
    db_session: AsyncSession,
) -> None:
    """The lightweight CHECK constraint rejects values outside supported tickers."""
    record = PriceHistory(
        ticker=IndexTicker.BTC_USD,
        price=Decimal("100.5"),
        timestamp=1_700_000_002,
    )
    record.ticker = "xau_usd"
    db_session.add(record)

    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_zero_price_is_rejected_by_database_check_constraint(
    db_session: AsyncSession,
) -> None:
    """The positive-price CHECK constraint rejects zero values."""
    db_session.add(
        build_price_history(
            ticker=IndexTicker.BTC_USD,
            price=Decimal("0"),
            timestamp=1_700_000_003,
        )
    )

    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_get_latest_returns_newest_timestamp(
    db_session: AsyncSession,
    seed_price_history: SeedPriceHistory,
    price_repository: PriceRepository,
) -> None:
    """Latest query orders records by timestamp descending."""
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.ETH_USD,
                price=Decimal("2000.1"),
                timestamp=timestamp,
            )
            for timestamp in (1_700_000_010, 1_700_000_030, 1_700_000_020)
        ]
    )

    latest = await price_repository.get_latest(db_session, IndexTicker.ETH_USD)

    assert latest is not None
    assert latest.timestamp == 1_700_000_030


async def test_get_by_ticker_returns_stable_descending_page(
    db_session: AsyncSession,
    seed_price_history: SeedPriceHistory,
    price_repository: PriceRepository,
) -> None:
    """Ticker history is paginated in stable timestamp-descending order."""
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("3000.1"),
                timestamp=timestamp,
            )
            for timestamp in (1_700_000_100, 1_700_000_101, 1_700_000_102, 1_700_000_103)
        ]
    )

    records = await price_repository.get_by_ticker(
        db_session,
        IndexTicker.BTC_USD,
        limit=2,
        offset=1,
    )

    assert [record.timestamp for record in records] == [1_700_000_102, 1_700_000_101]


async def test_get_by_period_includes_both_timestamp_boundaries(
    db_session: AsyncSession,
    seed_price_history: SeedPriceHistory,
    price_repository: PriceRepository,
) -> None:
    """Range query includes both start and end timestamps."""
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.ETH_USD,
                price=Decimal("4000.1"),
                timestamp=timestamp,
            )
            for timestamp in (99, 100, 150, 199, 200)
        ]
    )

    records = await price_repository.get_by_period(
        db_session,
        IndexTicker.ETH_USD,
        start_timestamp=100,
        end_timestamp=200,
        limit=10,
        offset=0,
    )

    assert [record.timestamp for record in records] == [200, 199, 150, 100]


async def test_count_methods_support_pagination_totals(
    db_session: AsyncSession,
    seed_price_history: SeedPriceHistory,
    price_repository: PriceRepository,
) -> None:
    """Count queries return totals needed by paginated API responses."""
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("5000.1"),
                timestamp=timestamp,
            )
            for timestamp in (100, 150, 200)
        ]
    )

    assert await price_repository.count_by_ticker(db_session, IndexTicker.BTC_USD) == 3
    assert (
        await price_repository.count_by_period(
            db_session,
            IndexTicker.BTC_USD,
            start_timestamp=100,
            end_timestamp=200,
        )
        == 3
    )
