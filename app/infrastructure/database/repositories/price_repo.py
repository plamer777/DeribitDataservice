"""SQLModel implementation of the price history repository."""

from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import func
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.infrastructure.database.models.price_history import PriceHistory
from app.infrastructure.database.repositories.base import AbstractPriceRepository
from app.infrastructure.deribit.schemas import IndexTicker


class SQLModelPriceRepository(AbstractPriceRepository):
    """Persist and query price observations through SQLModel."""

    def __init__(self, model: type[PriceHistory]) -> None:
        """Store the mapped model class used by all statements.

        Args:
            model: SQLModel table class for price history.
        """
        self._model = model

    async def create(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
        price: Decimal,
        timestamp: int,
    ) -> PriceHistory:
        """Persist a new price observation."""
        record = self._model(
            ticker=ticker.value,
            price=price,
            timestamp=timestamp,
        )

        session.add(record)
        await session.flush()
        await session.refresh(record)

        return record

    async def get_latest(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
    ) -> PriceHistory | None:
        """Return the latest price observation for a ticker."""
        statement = (
            select(self._model)
            .where(self._model.ticker == ticker.value)
            .order_by(self._model.timestamp.desc())
            .limit(1)
        )

        result = await session.exec(statement)
        return result.first()

    async def get_by_ticker(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
        limit: int,
        offset: int,
    ) -> Sequence[PriceHistory]:
        """Return paginated price history for a ticker."""
        statement = (
            select(self._model)
            .where(self._model.ticker == ticker.value)
            .order_by(self._model.timestamp.desc())
            .limit(limit)
            .offset(offset)
        )

        result = await session.exec(statement)
        return result.all()

    async def get_by_period(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
        *,
        start_timestamp: int,
        end_timestamp: int,
        limit: int,
        offset: int,
    ) -> Sequence[PriceHistory]:
        """Return price observations within `[start_timestamp, end_timestamp)`."""
        statement = (
            select(self._model)
            .where(
                self._model.ticker == ticker.value,
                self._model.timestamp >= start_timestamp,
                self._model.timestamp < end_timestamp,
            )
            .order_by(self._model.timestamp.desc())
            .limit(limit)
            .offset(offset)
        )

        result = await session.exec(statement)
        return result.all()

    async def count_by_ticker(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
    ) -> int:
        """Return the number of observations for a ticker."""
        statement = (
            select(func.count())
            .select_from(self._model)
            .where(self._model.ticker == ticker.value)
        )

        result = await session.exec(statement)
        return result.one()

    async def count_by_period(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
        *,
        start_timestamp: int,
        end_timestamp: int,
    ) -> int:
        """Return the number of observations within a timestamp range."""
        statement = (
            select(func.count())
            .select_from(self._model)
            .where(
                self._model.ticker == ticker.value,
                self._model.timestamp >= start_timestamp,
                self._model.timestamp < end_timestamp,
            )
        )

        result = await session.exec(statement)
        return result.one()
