"""Synchronous bridge between Celery tasks and the async collection use case."""

import asyncio
from collections.abc import Callable
from typing import Protocol

from app.core.container import Container
from app.schemas.collection import PriceCollectionReport


class PriceCollectionUseCase(Protocol):
    """Narrow contract of the collection use case used by the worker."""

    async def collect(self) -> PriceCollectionReport:
        """Collect and persist prices, returning the run report."""
        ...


class CollectionContainer(Protocol):
    """Narrow container contract needed to run one collection pass.

    The production `Container` satisfies it structurally; tests provide a
    lightweight double without opening HTTP or database resources.
    """

    @property
    def price_collector_service(self) -> PriceCollectionUseCase:
        """Return the started collection use case."""
        ...

    def start(self) -> None:
        """Open loop-bound resources."""
        ...

    async def stop(self) -> None:
        """Close loop-bound resources."""
        ...


class CollectionRunner:
    """Run one collection pass inside a dedicated worker event loop.

    Celery tasks are synchronous, while the Deribit client and SQLAlchemy are
    asynchronous. Every run builds its own container and closes loop-bound
    resources before the loop is torn down: aiohttp sessions and database
    engines cannot be reused across event loops.
    """

    def __init__(self, container_factory: Callable[[], CollectionContainer] = Container) -> None:
        """Store the composition root factory used for each run.

        Args:
            container_factory: Builds a fresh container per run; injectable so
                tests can replace the real external boundaries.
        """
        self._container_factory = container_factory

    def run(self) -> PriceCollectionReport:
        """Execute one collection pass and return its report."""
        return asyncio.run(self._run_with_lifecycle())

    async def _run_with_lifecycle(self) -> PriceCollectionReport:
        """Open loop-bound resources, collect prices, and always close them."""
        container = self._container_factory()
        container.start()

        try:
            return await container.price_collector_service.collect()
        finally:
            await container.stop()
