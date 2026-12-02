"""Tests for readiness endpoint behavior and container-backed providers."""

import httpx
import pytest
from fastapi import FastAPI, HTTPException, Request, status

from app.api.dependencies.container import (
    get_container,
    get_deribit_client,
    get_price_collector_service,
    get_price_query_service,
    get_price_repository,
)
from app.api.v1.health import health
from app.schemas.health import HealthResponse
from tests.core.helpers.builders import build_container


async def test_health_route_reports_ok_after_lifespan_startup(api_client: httpx.AsyncClient) -> None:
    """The HTTP route exposes readiness only inside the managed lifespan."""
    response = await api_client.get("/health")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "ok"}


async def test_health_rejects_requests_before_container_startup() -> None:
    """Readiness fails closed when the lifecycle has not started."""
    with pytest.raises(HTTPException) as exc_info:
        await health(build_container())

    assert exc_info.value.status_code == status.HTTP_503_SERVICE_UNAVAILABLE


async def test_health_returns_schema_for_started_container() -> None:
    """The endpoint returns the stable health response schema."""
    container = build_container()
    container.start()
    try:
        response = await health(container)
    finally:
        await container.stop()

    assert response == HealthResponse()


async def test_dependency_providers_return_container_owned_objects(
    api_client: httpx.AsyncClient,
    started_api_app: FastAPI,
) -> None:
    """FastAPI providers expose exactly the dependencies owned by the container."""
    assert (await api_client.get("/health")).status_code == status.HTTP_200_OK
    container = started_api_app.state.container
    scope = {
        "type": "http",
        "app": started_api_app,
        "method": "GET",
        "path": "/health",
        "headers": [],
    }
    request = Request(scope)

    assert get_container(request) is container
    assert get_deribit_client(request) is container.deribit_client
    assert get_price_repository(request) is container.price_repository
    assert get_price_collector_service(request) is container.price_collector_service
    assert get_price_query_service(request) is container.price_query_service
