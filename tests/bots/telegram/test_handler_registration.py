"""Tests that thin handlers are registered and call their actions."""

from typing import cast

from telebot.async_telebot import AsyncTeleBot

from app.bots.telegram.actions.callbacks.router import CallbackRouter
from app.bots.telegram.actions.commands.fallback import FallbackHandler
from app.bots.telegram.actions.commands.history import HistoryHandler
from app.bots.telegram.actions.commands.navigation import NavigationHandler
from app.bots.telegram.actions.commands.period import PricesByDateHandler
from app.bots.telegram.actions.commands.price import PriceHandler
from app.bots.telegram.actions.errors import ErrorResponder
from app.bots.telegram.handlers import callbacks, dates, fallback, prices, start
from app.bots.telegram.rendering.errors import ErrorRenderer
from app.bots.telegram.rendering.history import HistoryRenderer
from app.bots.telegram.rendering.navigation import NavigationRenderer
from app.bots.telegram.rendering.period import PeriodRenderer
from app.bots.telegram.rendering.price import PriceRenderer
from tests.bots.telegram.helpers.builders import build_context
from tests.bots.telegram.helpers.doubles import FakeBot
from tests.bots.telegram.helpers.factories import build_callback, build_message, build_record


async def test_registered_handlers_dispatch_to_actions() -> None:
    """Every thin handler is registered and delegates to its action."""
    fake = FakeBot()
    bot = cast(AsyncTeleBot, fake)
    context = build_context()
    context.query_service.get_latest.return_value = build_record()
    context.query_service.get_history.return_value = [build_record()]
    context.query_service.count_history.return_value = 1
    context.query_service.get_by_period.return_value = [build_record()]
    context.query_service.count_by_period.return_value = 1
    responder = ErrorResponder(ErrorRenderer())

    start.register(bot, NavigationHandler(NavigationRenderer()), responder)
    prices.register(
        bot,
        PriceHandler(context, PriceRenderer()),
        HistoryHandler(context, HistoryRenderer()),
        responder,
    )
    dates.register(bot, PricesByDateHandler(context, PeriodRenderer()), responder)
    callbacks.register(
        bot,
        CallbackRouter(
            PriceHandler(context, PriceRenderer()),
            HistoryHandler(context, HistoryRenderer()),
            PricesByDateHandler(context, PeriodRenderer()),
        ),
        responder,
    )
    fallback.register(bot, FallbackHandler(NavigationRenderer()), responder)

    assert len(fake.message_handlers) == 7
    assert len(fake.callback_handlers) == 1

    messages = (
        build_message("/start"),
        build_message("/help"),
        build_message("/latest btc_usd"),
        build_message("/prices btc_usd"),
        build_message("/by_date btc_usd 2024-05-01"),
        build_message("plain text"),
        build_message(""),
    )
    for handler, message in zip(fake.message_handlers, messages, strict=True):
        await handler(message)

    await fake.callback_handlers[0](build_callback("latest:btc_usd"))

    stale_call = build_callback("latest:btc_usd")
    stale_call.message = None
    await fake.callback_handlers[0](stale_call)

    assert fake.send_message.await_count == 8
    assert fake.answer_callback_query.await_count == 2
