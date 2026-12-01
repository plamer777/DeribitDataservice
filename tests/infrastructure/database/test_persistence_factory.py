"""Integration-adjacent tests for persistence factory lifecycle behavior."""

from decimal import Decimal

from sqlmodel import select

from app.domain.ticker import IndexTicker
from app.infrastructure.database.engine.factory import PersistenceFactory
from app.infrastructure.database.models.price_history import PriceHistory
from tests.infrastructure.database.helpers.builders import build_price_history


def test_engine_and_session_factories_are_cached(
    persistence_factory: PersistenceFactory,
) -> None:
    """Repeated property access reuses the same engine and sessionmaker."""
    assert persistence_factory.engine is persistence_factory.engine
    assert persistence_factory.sessions is persistence_factory.sessions


async def test_get_session_allows_caller_owned_multiple_commits(
    persistence_factory: PersistenceFactory,
) -> None:
    """The convenience context manager does not pre-open or own transactions."""
    async with persistence_factory.get_session() as session:
        assert not session.in_transaction()

        session.add(
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("1000.1"),
                timestamp=1_700_001_000,
            )
        )
        await session.commit()
        assert not session.in_transaction()

        session.add(
            build_price_history(
                ticker=IndexTicker.ETH_USD,
                price=Decimal("2000.1"),
                timestamp=1_700_001_001,
            )
        )
        await session.commit()
        assert not session.in_transaction()

    async with persistence_factory.get_session() as verification_session:
        result = await verification_session.exec(select(PriceHistory))
        records = result.all()

    assert len(records) == 2
