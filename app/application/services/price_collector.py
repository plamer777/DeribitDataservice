"""Application use case for collecting index prices from Deribit."""

import time
from collections.abc import Sequence

from sqlalchemy.exc import SQLAlchemyError

from app.application.contracts.deribit import AbstractDeribitClient
from app.application.factories.price_observation import PriceObservationFactory
from app.application.normalization.tickers import IndexTickerNormalizer
from app.application.reporting.collection import CollectionReporter
from app.application.validation.deribit_payload import IndexPriceValidator
from app.domain.ticker import IndexTicker
from app.infrastructure.database.engine.factory import PersistenceFactory
from app.infrastructure.database.models.price_history import PriceHistory
from app.infrastructure.database.repositories.base import AbstractPriceRepository
from app.infrastructure.deribit.exceptions import DeribitError
from app.schemas.collection import PriceCollectionFailure, PriceCollectionReport


class PriceCollectorService:
    """Orchestrate one collection run, delegating validation, building, and reporting.

    The service owns the run order and transaction boundaries only: ticker
    normalization, payload validation, observation construction with its
    timestamp, failure classification, and logging live in dedicated
    collaborators. A run is sequential and per-ticker isolated, so a failing
    ticker never rolls back an already persisted one.
    """

    def __init__(
        self,
        deribit_client: AbstractDeribitClient,
        price_repository: AbstractPriceRepository[PriceHistory],
        persistence_factory: PersistenceFactory,
        observation_factory: PriceObservationFactory,
    ) -> None:
        """Store the boundaries and collaborators used by a collection run.

        Args:
            deribit_client: Started client used to fetch raw Deribit payloads.
            price_repository: SQL boundary for price history records.
            persistence_factory: Factory owning session construction.
            observation_factory: Factory stamping and building new observations.
        """
        self._deribit_client = deribit_client
        self._price_repository = price_repository
        self._persistence_factory = persistence_factory
        self._observation_factory = observation_factory

        self._ticker_normalizer = IndexTickerNormalizer()
        self._price_validator = IndexPriceValidator()
        self._reporter = CollectionReporter()

    async def collect(
        self,
        tickers: Sequence[IndexTicker | str] | None = None,
    ) -> PriceCollectionReport:
        """Run one collection pass over the requested tickers.

        Tickers are processed sequentially. Each ticker gets its own boundary
        error handling and its own transaction, so a failure is recorded in the
        report and the remaining tickers are still attempted. A successfully
        fetched but rejected payload does not count as fetched and is not
        persisted.

        Persistence is idempotent per natural key `(ticker, timestamp)`: when a
        concurrent writer already stored the same key, the existing row is kept
        and the observation is counted as a duplicate instead of an error.

        Args:
            tickers: Tickers to collect. All supported tickers are used when
                omitted; equivalent values are collapsed while preserving the
                first-seen order, and an unsupported value aborts the run before
                any external call is made.

        Returns:
            Per-run summary with requested, fetched, saved and duplicate counts
            plus per-ticker failures carrying `error_type`, `detail` and
            `retryable`.

        Raises:
            UnsupportedPriceTickerError: A requested ticker is outside the
                supported set.
        """
        selected_tickers = self._ticker_normalizer.normalize_many(tickers)
        failures: list[PriceCollectionFailure] = []
        fetched_count = 0
        saved_count = 0
        duplicate_count = 0

        for ticker in selected_tickers:
            started_at = time.monotonic()

            try:
                price = self._price_validator.extract_price(
                    await self._deribit_client.get_index_price(ticker)
                )
                fetched_count += 1

                record = self._observation_factory.create(ticker, price)
                inserted = await self._persist(record)
            except (DeribitError, SQLAlchemyError) as exc:
                failure = self._reporter.build_failure(ticker, exc)
                failures.append(failure)
                self._reporter.log_failure(failure, duration=time.monotonic() - started_at)
            else:
                if inserted:
                    saved_count += 1
                else:
                    duplicate_count += 1

                self._reporter.log_collected(
                    record,
                    inserted=inserted,
                    duration=time.monotonic() - started_at,
                )

        report = PriceCollectionReport(
            requested_count=len(selected_tickers),
            fetched_count=fetched_count,
            saved_count=saved_count,
            duplicate_count=duplicate_count,
            failures=tuple(failures),
        )
        self._reporter.log_summary(report)
        return report

    async def _persist(self, record: PriceHistory) -> bool:
        """Persist one observation in its own transaction.

        The service owns the commit boundary: the repository only executes the
        insert and never commits or rolls back on its own.

        Args:
            record: Validated observation with its captured timestamp.

        Returns:
            Whether this run inserted a new row. An already existing natural key
            is a successful first-write replay and returns false.
        """
        async with self._persistence_factory.get_session() as session:
            inserted = await self._price_repository.create_if_absent(session, record)
            await session.commit()

        return inserted is not None
