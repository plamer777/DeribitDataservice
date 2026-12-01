"""Composition root for application dependencies and their lifecycle."""

from app.core.exceptions.container import ContainerNotStartedError
from app.core.settings import Settings, get_settings
from app.infrastructure.database.engine.factory import PersistenceFactory
from app.infrastructure.database.models.price_history import PriceHistory
from app.infrastructure.database.repositories.base import AbstractPriceRepository
from app.infrastructure.database.repositories.price_repo import PriceRepository
from app.infrastructure.deribit.client import DeribitClient
from app.infrastructure.deribit.exceptions import DeribitUnavailableError
from app.infrastructure.policies.retry import RetryPolicy


class Container:
    """Owns application dependencies, separating loop-free and managed resources."""

    def __init__(self, config: Settings | None = None) -> None:
        """Create loop-free factories and value objects without opening resources.

        Args:
            config: Settings to wire; the shared settings object is used when omitted.
        """
        self._settings = config or get_settings()
        self._persistence_factory = PersistenceFactory(self._settings)
        self._price_repository = PriceRepository(PriceHistory)
        self._deribit_retry_policy = RetryPolicy(
            attempts=self._settings.DERIBIT_RETRY_ATTEMPTS,
            backoff=self._settings.DERIBIT_RETRY_BACKOFF_SECONDS,
            retryable_exceptions=(DeribitUnavailableError,),
        )
        self._deribit_client: DeribitClient | None = None

    @property
    def settings(self) -> Settings:
        """Return the wired application settings."""
        return self._settings

    @property
    def persistence_factory(self) -> PersistenceFactory:
        """Return the loop-free database engine/session factory."""
        return self._persistence_factory

    @property
    def price_repository(self) -> AbstractPriceRepository[PriceHistory]:
        """Return the stateless price repository."""
        return self._price_repository

    @property
    def is_started(self) -> bool:
        """Return whether loop-bound dependencies are currently open."""
        return self._deribit_client is not None and self._deribit_client.is_started

    @property
    def deribit_client(self) -> DeribitClient:
        """Return the started Deribit client.

        Returns:
            Shared client owned by the container.

        Raises:
            ContainerNotStartedError: The client was requested before startup
                or after shutdown.
        """
        if not self.is_started or self._deribit_client is None:
            raise ContainerNotStartedError("deribit_client")
        return self._deribit_client

    def start(self) -> None:
        """Open loop-bound resources managed by the container.

        The method is synchronous because `aiohttp.ClientSession` construction is
        synchronous, but it must be invoked inside a running event loop. FastAPI's
        lifespan and async worker wrappers satisfy that requirement. Repeated calls
        are safe and keep the already opened resources.
        """
        if self._deribit_client is None:
            self._deribit_client = DeribitClient.from_settings(
                self._settings,
                retry_policy=self._deribit_retry_policy,
            )

    async def stop(self) -> None:
        """Close managed resources in reverse ownership order.

        The method is idempotent: database cleanup runs even when startup never
        completed. If closing the Deribit session fails, its handle is preserved
        so a repeated shutdown attempt can retry the close.
        """
        deribit_client = self._deribit_client

        try:
            if deribit_client is not None:
                await deribit_client.close()
                self._deribit_client = None
        finally:
            await self._persistence_factory.close()
