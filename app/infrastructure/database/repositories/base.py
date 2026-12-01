"""Repository contracts for price history persistence."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from decimal import Decimal

from sqlmodel.ext.asyncio.session import AsyncSession

from app.infrastructure.database.models.price_history import PriceHistory
from app.infrastructure.deribit.schemas import IndexTicker


class AbstractPriceRepository(ABC):
    """SQL boundary for price history records."""

    @abstractmethod
    async def create(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
        price: Decimal,
        timestamp: int,
    ) -> PriceHistory:
        """Persist a new price observation."""
        raise NotImplementedError

    @abstractmethod
    async def get_latest(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
    ) -> PriceHistory | None:
        """Return the latest price observation for a ticker."""
        raise NotImplementedError

    @abstractmethod
    async def get_by_ticker(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
        limit: int,
        offset: int,
    ) -> Sequence[PriceHistory]:
        """Return paginated price history for a ticker."""
        raise NotImplementedError

    @abstractmethod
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
        """Return price observations within a timestamp range."""
        raise NotImplementedError

    @abstractmethod
    async def count_by_ticker(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
    ) -> int:
        """Return the number of observations for a ticker."""
        raise NotImplementedError

    @abstractmethod
    async def count_by_period(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
        *,
        start_timestamp: int,
        end_timestamp: int,
    ) -> int:
        """Return the number of observations within a timestamp range."""
        raise NotImplementedError
