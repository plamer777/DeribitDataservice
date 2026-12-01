"""Factory for assembling the FastAPI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import health
from app.core.container import Container


class AppFactory:
    """Build the FastAPI application with a managed dependency lifecycle."""

    def __init__(self, container: Container | None = None) -> None:
        """Store the composition root used by the built application.

        Args:
            container: Shared container; a new one is created when omitted.
        """
        self._container = container or Container()

    def create(self) -> FastAPI:
        """Assemble application state and routers into a FastAPI instance.

        Returns:
            Configured FastAPI application.
        """
        settings = self._container.settings
        app = FastAPI(
            title=settings.APP_NAME,
            version=settings.APP_VERSION,
            lifespan=self._lifespan,
        )
        app.state.container = self._container
        app.include_router(health.router)
        return app

    @asynccontextmanager
    async def _lifespan(self, _app: FastAPI) -> AsyncIterator[None]:
        """Start managed dependencies before serving and close them afterwards.

        Args:
            _app: FastAPI instance being served; the container is already present
                on `app.state` when this hook runs.

        Yields:
            Control for the application's serving lifetime.
        """
        self._container.start()
        try:
            yield
        finally:
            await self._container.stop()
