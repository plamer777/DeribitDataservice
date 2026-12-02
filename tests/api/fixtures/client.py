"""ASGI application and HTTP client fixtures for API tests."""

from collections.abc import AsyncIterator

import httpx
import pytest_asyncio
from fastapi import FastAPI

from app.application.app_factory import AppFactory
from app.core.container import Container
from app.core.settings import Settings


@pytest_asyncio.fixture(loop_scope="session")
async def started_api_app(migrated_test_settings: Settings) -> AsyncIterator[FastAPI]:
    """Run a test-database-backed application inside its real lifespan."""
    container = Container(migrated_test_settings)
    app = AppFactory(container).create()

    async with app.router.lifespan_context(app):
        yield app


@pytest_asyncio.fixture(loop_scope="session")
async def api_client(started_api_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """Provide an in-process HTTP client bound to the started ASGI application."""
    transport = httpx.ASGITransport(app=started_api_app)

    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as client:
        yield client
