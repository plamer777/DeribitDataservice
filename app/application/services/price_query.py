"""Application use case for reading stored price history."""

from collections.abc import Sequence

from app.application.normalization.tickers import IndexTickerNormalizer
from app.application.validation.period import PeriodBoundary, PeriodResolver
from app.application.validation.price_query import PriceQueryValidator
from app.domain.ticker import IndexTicker
from app.infrastructure.database.engine.factory import PersistenceFactory
from app.infrastructure.database.models.price_history import PriceHistory
from app.infrastructure.database.repositories.base import AbstractPriceRepository
from app.schemas.prices import PriceRecordResponse


class PriceQueryService:
    """Read stored price history and assemble API-ready responses.

    Every call opens its own session and performs reads only: the service never
    commits and never mutates stored observations. Returned records are already
    converted into `PriceRecordResponse`, so routers stay flat and contain no
    ORM-to-schema mapping.
    """

    def __init__(
        self,
        price_repository: AbstractPriceRepository[PriceHistory],
        persistence_factory: PersistenceFactory,
    ) -> None:
        """Store the repository and session factory used by read operations.

        Args:
            price_repository: SQL boundary for price history reads.
            persistence_factory: Factory owning session construction; the
                service opens one session per call and never commits it.
        """
        self._price_repository = price_repository
        self._persistence_factory = persistence_factory

        self._ticker_normalizer = IndexTickerNormalizer()
        self._query_validator = PriceQueryValidator()
        self._period_resolver = PeriodResolver()

    async def get_latest(self, ticker: IndexTicker | str) -> PriceRecordResponse | None:
        """Return the newest stored observation for a supported ticker.

        Args:
            ticker: Domain ticker or its string value, for example `btc_usd`.

        Returns:
            The observation with the greatest timestamp, or `None` when the
            ticker has no stored observations yet.

        Raises:
            UnsupportedPriceTickerError: The ticker is outside the supported set.
        """
        normalized_ticker = self._ticker_normalizer.normalize_one(ticker)

        async with self._persistence_factory.get_session() as session:
            record = await self._price_repository.get_latest(session, normalized_ticker)

        return None if record is None else PriceRecordResponse.model_validate(record)

    async def get_history(
        self,
        ticker: IndexTicker | str,
        *,
        limit: int,
        offset: int,
    ) -> Sequence[PriceRecordResponse]:
        """Return one stable timestamp-descending history page.

        The page is ordered by timestamp descending, so equal timestamps cannot
        reorder rows between requests for the same ticker.

        Args:
            ticker: Domain ticker or its string value.
            limit: Maximum number of observations in the page; must be positive.
            offset: Number of newest observations to skip; must be non-negative.

        Returns:
            Up to `limit` observations ordered from newest to oldest; an empty
            sequence when the offset is past the stored history.

        Raises:
            UnsupportedPriceTickerError: The ticker is outside the supported set.
            InvalidPriceLimitError: `limit` is zero or negative.
            InvalidPriceOffsetError: `offset` is negative.
        """
        normalized_ticker = self._ticker_normalizer.normalize_one(ticker)
        self._query_validator.validate_pagination(limit=limit, offset=offset)

        async with self._persistence_factory.get_session() as session:
            records = await self._price_repository.get_by_ticker(
                session,
                normalized_ticker,
                limit=limit,
                offset=offset,
            )

        return self._to_responses(records)

    async def get_by_period(
        self,
        ticker: IndexTicker | str,
        *,
        start: PeriodBoundary,
        end: PeriodBoundary,
        limit: int,
        offset: int,
    ) -> Sequence[PriceRecordResponse]:
        """Return one history page inside the inclusive period `[start, end]`.

        Boundaries are resolved to UNIX seconds UTC before the query: `date`
        values mean midnight UTC for the start and 23:59:59 UTC for the end,
        naive datetimes are treated as UTC, and offset-aware values are
        converted to UTC. ISO 8601 strings are accepted in both extended and
        basic notation, with a space or `T` separator and an optional
        `Z`/offset suffix. Raw UNIX seconds (int or float) are also accepted for
        machine-generated boundaries.

        Equal boundaries are valid: two equal dates select the whole day, so
        the current day can be requested without computing its end.

        Args:
            ticker: Domain ticker or its string value.
            start: Inclusive period boundary, for example `2024-05-01`.
            end: Inclusive period boundary, for example `2024-05-02T00:00:00Z`.
            limit: Maximum number of observations in the page; must be positive.
            offset: Number of newest observations in the period to skip.

        Returns:
            Up to `limit` observations inside the period, newest first.

        Raises:
            UnsupportedPriceTickerError: The ticker is outside the supported set.
            InvalidPricePeriodFormatError: A boundary is not a supported date.
            InvalidPricePeriodError: `end` is before `start`.
            InvalidPriceLimitError: `limit` is zero or negative.
            InvalidPriceOffsetError: `offset` is negative.
        """
        normalized_ticker = self._ticker_normalizer.normalize_one(ticker)
        self._query_validator.validate_pagination(limit=limit, offset=offset)
        start_timestamp, end_timestamp = self._period_resolver.resolve(start=start, end=end)

        async with self._persistence_factory.get_session() as session:
            records = await self._price_repository.get_by_period(
                session,
                normalized_ticker,
                start_timestamp=start_timestamp,
                end_timestamp=end_timestamp,
                limit=limit,
                offset=offset,
            )

        return self._to_responses(records)

    async def count_history(self, ticker: IndexTicker | str) -> int:
        """Return the total number of observations for pagination metadata.

        Args:
            ticker: Domain ticker or its string value.

        Returns:
            Number of stored observations for the ticker; `0` when none exist.

        Raises:
            UnsupportedPriceTickerError: The ticker is outside the supported set.
        """
        normalized_ticker = self._ticker_normalizer.normalize_one(ticker)

        async with self._persistence_factory.get_session() as session:
            return await self._price_repository.count_by_ticker(session, normalized_ticker)

    async def count_by_period(
        self,
        ticker: IndexTicker | str,
        *,
        start: PeriodBoundary,
        end: PeriodBoundary,
    ) -> int:
        """Return the total number of observations inside an inclusive period.

        Boundary resolution matches `get_by_period`, so a page and its total
        always describe the same period.

        Args:
            ticker: Domain ticker or its string value.
            start: Inclusive period boundary.
            end: Inclusive period boundary.

        Returns:
            Number of observations inside `[start, end]`.

        Raises:
            UnsupportedPriceTickerError: The ticker is outside the supported set.
            InvalidPricePeriodFormatError: A boundary is not a supported date.
            InvalidPricePeriodError: `end` is before `start`.
        """
        normalized_ticker = self._ticker_normalizer.normalize_one(ticker)
        start_timestamp, end_timestamp = self._period_resolver.resolve(start=start, end=end)

        async with self._persistence_factory.get_session() as session:
            return await self._price_repository.count_by_period(
                session,
                normalized_ticker,
                start_timestamp=start_timestamp,
                end_timestamp=end_timestamp,
            )

    @staticmethod
    def _to_responses(records: Sequence[PriceHistory]) -> Sequence[PriceRecordResponse]:
        """Convert stored observations into API-ready response schemas."""
        return [PriceRecordResponse.model_validate(record) for record in records]
