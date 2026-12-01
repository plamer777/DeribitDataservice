"""Factory for assembling the FastAPI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import health
from app.core.container import Container
from app.core.logging import configure_logging
from app.core.settings import APP_NAME, APP_VERSION


class AppFactory:
    """Build the FastAPI application with a managed dependency lifecycle."""

    def __init__(
        self,
        container: Container | None = None,
        *,
        app_name: str = APP_NAME,
        app_version: str = APP_VERSION,
    ) -> None:
        """Store the composition root and metadata used by the built application.

        Args:
            container: Shared container; a new one is created when omitted.
            app_name: Human-readable application title for FastAPI metadata.
            app_version: Application version for FastAPI metadata.
        """
        self._container = container or Container()
        self._app_name = app_name
        self._app_version = app_version

    def create(self) -> FastAPI:
        """Assemble application state and routers into a FastAPI instance.

        Returns:
            Configured FastAPI application.
        """
        settings = self._container.settings
        configure_logging(settings.LOG_LEVEL)

        app = FastAPI(
            title=self._app_name,
            version=self._app_version,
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
