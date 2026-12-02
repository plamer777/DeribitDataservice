"""FastAPI dependency providers backed by the application container."""

from fastapi import Request

from app.application.services.price_collector import PriceCollectorService
from app.application.services.price_query import PriceQueryService
from app.core.container import Container
from app.infrastructure.database.models.price_history import PriceHistory
from app.infrastructure.database.repositories.base import AbstractPriceRepository
from app.infrastructure.deribit.client import DeribitClient


def get_container(request: Request) -> Container:
    """Return the composition root stored on application state.

    Args:
        request: Current HTTP request bound to the FastAPI app.

    Returns:
        Container placed into `app.state` by the application factory.
    """
    return request.app.state.container


def get_deribit_client(request: Request) -> DeribitClient:
    """Return the lifecycle-managed Deribit client for injection into endpoints.

    Args:
        request: Current HTTP request bound to the FastAPI app.

    Returns:
        Shared Deribit client owned by the container.
    """
    return get_container(request).deribit_client


def get_price_repository(request: Request) -> AbstractPriceRepository[PriceHistory]:
    """Return the price repository for injection into endpoints.

    Args:
        request: Current HTTP request bound to the FastAPI app.

    Returns:
        Shared stateless price repository owned by the container.
    """
    return get_container(request).price_repository


def get_price_collector_service(request: Request) -> PriceCollectorService:
    """Return the started price collector service for injection into endpoints.

    Args:
        request: Current HTTP request bound to the FastAPI app.

    Returns:
        Lifecycle-managed collector service owned by the container.
    """
    return get_container(request).price_collector_service


def get_price_query_service(request: Request) -> PriceQueryService:
    """Return the price query service for injection into endpoints.

    Args:
        request: Current HTTP request bound to the FastAPI app.

    Returns:
        Stateless query service owned by the container.
    """
    return get_container(request).price_query_service
