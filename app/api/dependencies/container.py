"""FastAPI dependency providers backed by the application container."""

from fastapi import Request

from app.application.services.price_query import PriceQueryService
from app.core.container import Container


def get_container(request: Request) -> Container:
    """Return the composition root stored on application state.

    Args:
        request: Current HTTP request bound to the FastAPI app.

    Returns:
        Container placed into `app.state` by the application factory.
    """
    return request.app.state.container


def get_price_query_service(request: Request) -> PriceQueryService:
    """Return the price query service for injection into endpoints.

    Args:
        request: Current HTTP request bound to the FastAPI app.

    Returns:
        Stateless query service owned by the container.
    """
    return get_container(request).price_query_service
