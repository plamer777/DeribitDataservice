"""Composition root for the Telegram bot process."""

from app.application.services.price_query import PriceQueryService
from app.core.exceptions.container import ContainerNotStartedError
from app.core.settings import Settings
from app.infrastructure.database.engine.factory import PersistenceFactory
from app.infrastructure.database.models.price_history import PriceHistory
from app.infrastructure.database.repositories.price_repo import PriceRepository


class TelegramBotContainer:
    """Own only the read path required by the bot."""

    def __init__(self, config: Settings) -> None:
        """Create loop-free persistence and repository objects.

        Args:
            config: Application settings shared with the rest of the service.
        """
        self._settings = config
        self._persistence_factory = PersistenceFactory(config)
        self._price_repository = PriceRepository(PriceHistory)
        self._price_query_service: PriceQueryService | None = None

    @property
    def settings(self) -> Settings:
        """Return the settings wired into the bot."""
        return self._settings

    @property
    def price_query_service(self) -> PriceQueryService:
        """Return the started query use case.

        Raises:
            ContainerNotStartedError: The bot container was not started.
        """
        if self._price_query_service is None:
            raise ContainerNotStartedError("price_query_service")
        return self._price_query_service

    def start(self) -> None:
        """Create the read use case; repeated calls are safe."""
        if self._price_query_service is None:
            self._price_query_service = PriceQueryService(
                self._price_repository,
                self._persistence_factory,
            )

    async def stop(self) -> None:
        """Release database resources; repeated calls are safe."""
        self._price_query_service = None
        await self._persistence_factory.close()
