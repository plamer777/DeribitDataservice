"""Repository contracts for price history persistence."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from decimal import Decimal
from typing import Protocol

from sqlmodel.ext.asyncio.session import AsyncSession

from app.domain.ticker import IndexTicker


class PriceRecordProtocol(Protocol):
    """Structural shape required from a price history entity."""

    id: int | None
    ticker: IndexTicker
    price: Decimal
    timestamp: int


class AbstractPriceRepository[PriceRecordT: PriceRecordProtocol](ABC):
    """SQL boundary for price history records of one entity shape."""

    @abstractmethod
    async def create_if_absent(
        self,
        session: AsyncSession,
        record: PriceRecordT,
    ) -> PriceRecordT | None:
        """Persist a new observation or return none when its natural key exists."""

    @abstractmethod
    async def get_latest(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
    ) -> PriceRecordT | None:
        """Return the latest price observation for a ticker."""

    @abstractmethod
    async def get_by_ticker(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
        limit: int,
        offset: int,
    ) -> Sequence[PriceRecordT]:
        """Return paginated price history for a ticker."""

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
    ) -> Sequence[PriceRecordT]:
        """Return price observations within an inclusive timestamp range."""

    @abstractmethod
    async def count_by_ticker(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
    ) -> int:
        """Return the number of observations for a ticker."""

    @abstractmethod
    async def count_by_period(
        self,
        session: AsyncSession,
        ticker: IndexTicker,
        *,
        start_timestamp: int,
        end_timestamp: int,
    ) -> int:
        """Return the number of observations within an inclusive timestamp range."""
