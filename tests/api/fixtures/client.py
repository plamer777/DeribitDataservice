"""ASGI application and HTTP client fixtures for API tests."""

from collections.abc import AsyncIterator

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI

from app.application.app_factory import AppFactory
from app.core.container import Container
from tests.core.helpers.builders import build_container


@pytest.fixture
def api_app() -> tuple[Container, FastAPI]:
    """Build an isolated container-backed FastAPI application."""
    container = build_container()
    return container, AppFactory(container).create()


@pytest_asyncio.fixture(loop_scope="session")
async def started_api_app(api_app: tuple[Container, FastAPI]) -> AsyncIterator[FastAPI]:
    """Run the FastAPI lifespan around tests requiring started dependencies."""
    _, app = api_app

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
