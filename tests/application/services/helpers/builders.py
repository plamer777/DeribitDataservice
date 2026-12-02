"""Builders for application services wired against real persistence boundaries."""

from collections.abc import Callable

from app.application.factories.price_observation import PriceObservationFactory
from app.application.services.price_collector import PriceCollectorService
from app.application.services.price_query import PriceQueryService
from app.infrastructure.database.engine.factory import PersistenceFactory
from app.infrastructure.database.repositories.price_repo import PriceRepository
from tests.application.services.helpers.data import COLLECTION_TIMESTAMP
from tests.application.services.helpers.deribit_client import FakeDeribitClient


def build_collector(
    client: FakeDeribitClient,
    price_repository: PriceRepository,
    persistence_factory: PersistenceFactory,
    clock: Callable[[], float] | None = None,
) -> PriceCollectorService:
    """Build a collector with deterministic timestamp capture by default."""
    return PriceCollectorService(
        client,
        price_repository,
        persistence_factory,
        PriceObservationFactory(
            clock=clock if clock is not None else (lambda: float(COLLECTION_TIMESTAMP)),
        ),
    )


def build_query_service(
    price_repository: PriceRepository,
    persistence_factory: PersistenceFactory,
) -> PriceQueryService:
    """Build the query use case against the real test database."""
    return PriceQueryService(price_repository, persistence_factory)
