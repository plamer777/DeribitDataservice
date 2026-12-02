"""Lifecycle tests for the application composition root."""

import pytest

from app.application.services.price_collector import PriceCollectorService
from app.application.services.price_query import PriceQueryService
from app.core.exceptions.container import ContainerNotStartedError
from app.infrastructure.database.engine.factory import PersistenceFactory
from app.infrastructure.database.repositories.base import AbstractPriceRepository
from tests.core.helpers.builders import build_container


async def test_managed_dependencies_are_available_only_while_container_is_started() -> None:
    """Loop-bound dependencies cannot be used outside the managed lifecycle."""
    container = build_container()

    with pytest.raises(ContainerNotStartedError):
        _ = container.deribit_client
    with pytest.raises(ContainerNotStartedError):
        _ = container.price_query_service
    with pytest.raises(ContainerNotStartedError):
        _ = container.price_collector_service

    container.start()

    assert container.is_started
    assert container.deribit_client.is_started
    assert isinstance(container.price_query_service, PriceQueryService)
    assert isinstance(container.price_collector_service, PriceCollectorService)

    await container.stop()

    assert not container.is_started
    with pytest.raises(ContainerNotStartedError):
        _ = container.deribit_client
    with pytest.raises(ContainerNotStartedError):
        _ = container.price_query_service
    with pytest.raises(ContainerNotStartedError):
        _ = container.price_collector_service


async def test_start_and_stop_are_idempotent() -> None:
    """Repeated lifecycle transitions keep one session and shut down safely."""
    container = build_container()

    container.start()
    first_client = container.deribit_client
    container.start()

    assert container.deribit_client is first_client

    await container.stop()
    await container.stop()

    assert not container.is_started


def test_loop_free_dependencies_are_available_before_start() -> None:
    """Factories and stateless repositories do not wait for the event-loop lifecycle."""
    container = build_container()

    assert isinstance(container.persistence_factory, PersistenceFactory)
    assert isinstance(container.price_repository, AbstractPriceRepository)
