"""Builders for Telegram bot tests."""

from unittest.mock import create_autospec

from pydantic import SecretStr
from telebot.async_telebot import AsyncTeleBot

from app.application.services.price_query import PriceQueryService
from app.bots.telegram.core.bot_factory import QueryContainer
from app.bots.telegram.core.context import TelegramBotContext
from app.core.settings import Settings


def build_settings(token: SecretStr | None) -> Settings:
    """Build isolated settings with an optional Telegram token."""
    return Settings(DB_PASSWORD="", TELEGRAM_BOT_TOKEN=token, _env_file=None)


def build_query_container() -> QueryContainer:
    """Build a container double exposing a query service mock."""
    container = create_autospec(QueryContainer, instance=True)
    container.price_query_service = create_autospec(PriceQueryService, instance=True)
    return container


def build_context() -> TelegramBotContext:
    """Build handler context with a query-service mock."""
    return TelegramBotContext(create_autospec(PriceQueryService, instance=True), page_size=5)


def build_bot() -> AsyncTeleBot:
    """Build an AsyncTeleBot double."""
    return create_autospec(AsyncTeleBot, instance=True)
