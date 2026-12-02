"""Build and configure the Telegram bot instance."""

from typing import Protocol

from telebot.async_telebot import AsyncTeleBot

from app.application.services.price_query import PriceQueryService
from app.bots.telegram.actions.callbacks.router import CallbackRouter
from app.bots.telegram.actions.commands.fallback import FallbackHandler
from app.bots.telegram.actions.commands.history import HistoryHandler
from app.bots.telegram.actions.commands.navigation import NavigationHandler
from app.bots.telegram.actions.commands.period import PricesByDateHandler
from app.bots.telegram.actions.commands.price import PriceHandler
from app.bots.telegram.actions.errors import ErrorResponder
from app.bots.telegram.core.context import TelegramBotContext
from app.bots.telegram.exceptions import BotConfigurationError
from app.bots.telegram.handlers import callbacks, dates, fallback, prices, start
from app.bots.telegram.rendering.errors import ErrorRenderer
from app.bots.telegram.rendering.history import HistoryRenderer
from app.bots.telegram.rendering.navigation import NavigationRenderer
from app.bots.telegram.rendering.period import PeriodRenderer
from app.bots.telegram.rendering.price import PriceRenderer
from app.core.settings import Settings


class QueryContainer(Protocol):
    """Narrow container contract needed by the bot factory."""

    @property
    def price_query_service(self) -> PriceQueryService:
        """Return the started query use case."""
        ...


def create_bot(container: QueryContainer, settings: Settings) -> AsyncTeleBot:
    """Create an async bot and register all handlers.

    Args:
        container: Started container exposing the price query service.
        settings: Bot token, page size, and polling settings.

    Returns:
        Configured `AsyncTeleBot` instance.

    Raises:
        BotConfigurationError: The Telegram token is missing or empty.
    """
    token = settings.TELEGRAM_BOT_TOKEN
    if token is None or not token.get_secret_value().strip():
        raise BotConfigurationError

    bot = AsyncTeleBot(token.get_secret_value(), parse_mode="HTML")
    context = TelegramBotContext(
        container.price_query_service,
        settings.TELEGRAM_HISTORY_PAGE_SIZE,
    )
    responder = ErrorResponder(ErrorRenderer())
    navigation = NavigationHandler(NavigationRenderer())
    price = PriceHandler(context, PriceRenderer())
    history = HistoryHandler(context, HistoryRenderer())
    period = PricesByDateHandler(context, PeriodRenderer())
    router = CallbackRouter(price, history, period)
    fallback_handler = FallbackHandler(NavigationRenderer())

    start.register(bot, navigation, responder)
    prices.register(bot, price, history, responder)
    dates.register(bot, period, responder)
    callbacks.register(bot, router, responder)
    fallback.register(bot, fallback_handler, responder)

    return bot
