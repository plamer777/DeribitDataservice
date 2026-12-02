"""Integration tests for the price collection application service."""

import logging
from decimal import Decimal
from unittest.mock import Mock, create_autospec

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from sqlmodel.ext.asyncio.session import AsyncSession

from app.application.exceptions import UnsupportedPriceTickerError
from app.domain.ticker import IndexTicker
from app.infrastructure.database.engine.factory import PersistenceFactory
from app.infrastructure.database.repositories.price_repo import PriceRepository
from app.infrastructure.deribit.exceptions import DeribitUnavailableError
from tests.application.services.helpers.builders import build_collector
from tests.application.services.helpers.data import COLLECTION_TIMESTAMP
from tests.application.services.helpers.deribit_client import (
    FakeDeribitClient,
    successful_index_price_payload,
)
from tests.infrastructure.database.fixtures.database import SeedPriceHistory
from tests.infrastructure.database.helpers.builders import build_price_history


async def test_collect_persists_all_supported_tickers_with_captured_timestamp(
    caplog: pytest.LogCaptureFixture,
    db_session: AsyncSession,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """A successful run fetches and commits every supported ticker independently."""
    client = FakeDeribitClient(
        {
            IndexTicker.BTC_USD: successful_index_price_payload("99123.123456789012"),
            IndexTicker.ETH_USD: successful_index_price_payload("3456.5"),
        }
    )
    service = build_collector(client, price_repository, persistence_factory)

    with caplog.at_level(logging.INFO, logger="app.application.reporting.collection"):
        report = await service.collect()

    assert report.requested_count == 2
    assert report.fetched_count == 2
    assert report.saved_count == 2
    assert report.duplicate_count == 0
    assert report.failures == ()
    assert set(client.requests) == {IndexTicker.BTC_USD, IndexTicker.ETH_USD}

    btc = await price_repository.get_latest(db_session, IndexTicker.BTC_USD)
    eth = await price_repository.get_latest(db_session, IndexTicker.ETH_USD)

    assert btc is not None
    assert btc.price == Decimal("99123.123456789012")
    assert btc.timestamp == COLLECTION_TIMESTAMP
    assert eth is not None
    assert eth.price == Decimal("3456.5")
    assert eth.timestamp == COLLECTION_TIMESTAMP
    assert "price collected: ticker=btc_usd" in caplog.text
    assert "price collection finished: requested=2 fetched=2 saved=2 duplicates=0 failed=0" in caplog.text


async def test_collect_collapses_duplicate_tickers_before_fetching(
    db_session: AsyncSession,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Equivalent ticker spellings collapse into one fetch and one observation."""
    client = FakeDeribitClient(
        {IndexTicker.ETH_USD: successful_index_price_payload("3456.5")}
    )
    service = build_collector(client, price_repository, persistence_factory)

    report = await service.collect(["eth_usd", IndexTicker.ETH_USD])

    assert report.requested_count == 1
    assert report.fetched_count == 1
    assert client.requests == [IndexTicker.ETH_USD]
    assert await price_repository.count_by_ticker(db_session, IndexTicker.ETH_USD) == 1


async def test_collect_rejects_unsupported_ticker_before_fetching(
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """An unsupported ticker is rejected instead of reaching the external boundary."""
    client = FakeDeribitClient(
        {IndexTicker.BTC_USD: successful_index_price_payload("100000.1")}
    )
    service = build_collector(client, price_repository, persistence_factory)

    with pytest.raises(UnsupportedPriceTickerError, match="doge_usd"):
        await service.collect([IndexTicker.BTC_USD, "doge_usd"])

    assert client.requests == []


async def test_collect_preserves_successful_ticker_when_another_ticker_fails(
    db_session: AsyncSession,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """A transient failure of one ticker does not roll back the other ticker."""
    client = FakeDeribitClient(
        {
            IndexTicker.BTC_USD: DeribitUnavailableError(detail="transport error"),
            IndexTicker.ETH_USD: successful_index_price_payload("3456.5"),
        }
    )
    clock = Mock(return_value=float(COLLECTION_TIMESTAMP))
    service = build_collector(client, price_repository, persistence_factory, clock=clock)

    report = await service.collect()

    assert report.requested_count == 2
    assert report.fetched_count == 1
    assert report.saved_count == 1
    assert report.failed_count == 1
    assert report.failures[0].ticker == IndexTicker.BTC_USD
    assert report.failures[0].error_type == "DeribitUnavailableError"
    assert report.failures[0].retryable
    assert clock.call_count == 1

    assert await price_repository.count_by_ticker(db_session, IndexTicker.BTC_USD) == 0
    assert await price_repository.count_by_ticker(db_session, IndexTicker.ETH_USD) == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"jsonrpc": "2.0", "result": {"index_price": "0"}},
        {"jsonrpc": "2.0", "result": {"index_price": "1.1234567890123"}},
        {"jsonrpc": "2.0"},
        {
            "jsonrpc": "2.0",
            "result": {"index_price": "100.5"},
            "error": {"code": 10001, "message": "conflicting outcome"},
        },
        {"jsonrpc": "1.0", "result": {"index_price": "100.5"}},
    ],
)
async def test_collect_rejects_invalid_payload_without_persisting_price(
    payload: dict[str, object],
    db_session: AsyncSession,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Malformed envelopes and non-positive prices fail validation before persistence."""
    client = FakeDeribitClient({IndexTicker.BTC_USD: payload})
    service = build_collector(client, price_repository, persistence_factory)

    report = await service.collect([IndexTicker.BTC_USD])

    assert report.fetched_count == 0
    assert report.saved_count == 0
    assert report.failed_count == 1
    assert report.failures[0].error_type == "DeribitResponseError"
    assert not report.failures[0].retryable
    assert await price_repository.count_by_ticker(db_session, IndexTicker.BTC_USD) == 0


@pytest.mark.parametrize(
    ("code", "error_type", "retryable"),
    [
        (10028, "DeribitUnavailableError", True),
        (10001, "DeribitRequestError", False),
    ],
)
async def test_collect_classifies_json_rpc_errors_without_persisting_price(
    code: int,
    error_type: str,
    retryable: bool,
    db_session: AsyncSession,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """JSON-RPC errors are translated into transient/permanent failure metadata."""
    client = FakeDeribitClient(
        {
            IndexTicker.BTC_USD: {
                "jsonrpc": "2.0",
                "error": {"code": code, "message": "synthetic failure"},
            }
        }
    )
    service = build_collector(client, price_repository, persistence_factory)

    report = await service.collect([IndexTicker.BTC_USD])

    assert report.fetched_count == 0
    assert report.saved_count == 0
    assert report.failed_count == 1
    assert report.failures[0].error_type == error_type
    assert report.failures[0].retryable is retryable
    assert await price_repository.count_by_ticker(db_session, IndexTicker.BTC_USD) == 0


async def test_collect_treats_natural_key_conflict_as_replay_and_keeps_first_row(
    db_session: AsyncSession,
    seed_price_history: SeedPriceHistory,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """A concurrent natural-key conflict does not overwrite the first write."""
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("111.1"),
                timestamp=COLLECTION_TIMESTAMP,
            )
        ]
    )
    client = FakeDeribitClient(
        {IndexTicker.BTC_USD: successful_index_price_payload("100000.1")}
    )
    service = build_collector(client, price_repository, persistence_factory)

    report = await service.collect([IndexTicker.BTC_USD])

    assert report.fetched_count == 1
    assert report.saved_count == 0
    assert report.duplicate_count == 1
    assert report.failures == ()

    records = await price_repository.get_by_ticker(
        db_session,
        IndexTicker.BTC_USD,
        limit=10,
        offset=0,
    )
    assert len(records) == 1
    assert records[0].price == Decimal("111.1")


@pytest.mark.parametrize(
    ("error", "error_type", "detail", "retryable"),
    [
        (
            OperationalError("INSERT", {}, OSError("database unreachable")),
            "OperationalError",
            "database unreachable",
            True,
        ),
        (
            IntegrityError("INSERT", {}, OSError("constraint violation")),
            "IntegrityError",
            "constraint violation",
            False,
        ),
    ],
)
async def test_collect_classifies_repository_errors_without_hiding_failure(
    error: SQLAlchemyError,
    error_type: str,
    detail: str,
    retryable: bool,
    db_session: AsyncSession,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Transient and permanent database errors produce correct retry metadata."""
    client = FakeDeribitClient(
        {IndexTicker.BTC_USD: successful_index_price_payload("100000.1")}
    )
    repository = create_autospec(PriceRepository, instance=True)
    repository.create_if_absent.side_effect = error
    service = build_collector(client, repository, persistence_factory)

    report = await service.collect([IndexTicker.BTC_USD])

    assert report.fetched_count == 1
    assert report.saved_count == 0
    assert report.failed_count == 1
    assert report.failures[0].error_type == error_type
    assert report.failures[0].detail == detail
    assert "INSERT" not in report.failures[0].detail
    assert report.failures[0].retryable is retryable
    assert await price_repository.count_by_ticker(db_session, IndexTicker.BTC_USD) == 0


async def test_collect_repeated_same_observation_is_idempotent(
    db_session: AsyncSession,
    seed_price_history: SeedPriceHistory,
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Repeating the same ticker/timestamp/price succeeds without a duplicate row."""
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("100000.1"),
                timestamp=COLLECTION_TIMESTAMP,
            )
        ]
    )
    client = FakeDeribitClient(
        {IndexTicker.BTC_USD: successful_index_price_payload("100000.1")}
    )
    service = build_collector(client, price_repository, persistence_factory)

    report = await service.collect([IndexTicker.BTC_USD])

    assert report.fetched_count == 1
    assert report.saved_count == 0
    assert report.duplicate_count == 1
    assert report.failures == ()
    assert await price_repository.count_by_ticker(db_session, IndexTicker.BTC_USD) == 1


async def test_collect_does_not_hide_unexpected_programming_errors(
    persistence_factory: PersistenceFactory,
    price_repository: PriceRepository,
) -> None:
    """Only expected integration/persistence failures are converted into a report."""
    client = FakeDeribitClient({IndexTicker.BTC_USD: RuntimeError("broken double")})
    service = build_collector(client, price_repository, persistence_factory)

    with pytest.raises(RuntimeError, match="broken double"):
        await service.collect([IndexTicker.BTC_USD])
