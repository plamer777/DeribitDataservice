"""Tests for the Telegram bot composition root."""

import pytest

from app.application.services.price_query import PriceQueryService
from app.bots.telegram.core.container import TelegramBotContainer
from app.core.exceptions.container import ContainerNotStartedError
from app.core.settings import Settings


async def test_container_starts_and_stops_query_service() -> None:
    """The bot container exposes the query service only after start."""
    container = TelegramBotContainer(Settings(DB_PASSWORD="", _env_file=None))

    with pytest.raises(ContainerNotStartedError):
        _ = container.price_query_service

    container.start()
    assert isinstance(container.price_query_service, PriceQueryService)

    await container.stop()
    with pytest.raises(ContainerNotStartedError):
        _ = container.price_query_service


async def test_container_stop_is_idempotent() -> None:
    """Repeated stop calls release resources without failing."""
    container = TelegramBotContainer(Settings(DB_PASSWORD="", _env_file=None))
    container.start()

    await container.stop()
    await container.stop()


async def test_settings_property_and_repeated_start() -> None:
    """Settings are exposed and repeated start keeps one query service."""
    container = TelegramBotContainer(Settings(DB_PASSWORD="", _env_file=None))

    assert container.settings.DB_PASSWORD == ""
    container.start()
    first = container.price_query_service
    container.start()

    assert container.price_query_service is first
    await container.stop()
