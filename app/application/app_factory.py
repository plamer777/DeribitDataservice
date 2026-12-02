"""Factory for assembling the FastAPI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.api.v1 import health, prices
from app.application.exceptions import PriceQueryError
from app.core.container import Container
from app.core.logging import configure_logging
from app.core.settings import APP_NAME, APP_VERSION


def _handle_price_query_error(_request: Request, exc: Exception) -> JSONResponse:
    """Translate invalid query input into an HTTP 422 response.

    Args:
        _request: Request that triggered the application error.
        exc: Application error carrying the human-readable reason.

    Returns:
        JSON response with the error detail.
    """
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": str(exc)},
    )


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
        app.add_exception_handler(PriceQueryError, _handle_price_query_error)
        app.include_router(health.router)
        app.include_router(prices.router)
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
