"""Tests for bot error mapping and guards."""

from telebot import types

from app.application.exceptions import InvalidPriceLimitError
from app.bots.telegram.actions.errors import ErrorResponder
from app.bots.telegram.exceptions import (
    EmptyCommandError,
    HistoryUsageError,
    InvalidCallbackTimestampError,
)
from app.bots.telegram.guards.errors import guard_callback, guard_message
from app.bots.telegram.rendering.errors import ErrorRenderer
from tests.bots.telegram.helpers.builders import build_bot
from tests.bots.telegram.helpers.factories import build_callback, build_message


def test_responder_maps_known_and_unexpected_errors() -> None:
    """Known errors keep their text; unexpected errors get a generic reply."""
    responder = ErrorResponder(ErrorRenderer())

    assert "limit" in responder.describe(InvalidPriceLimitError())
    assert "Не удалось выполнить" in responder.describe(RuntimeError("boom"))


async def test_message_guard_replies_to_failures() -> None:
    """A failing message handler sends an HTML error instead of raising."""
    bot = build_bot()
    responder = ErrorResponder(ErrorRenderer())

    @guard_message(bot, responder)
    async def failing(message: types.Message) -> None:
        await bot.send_message(message.chat.id, "before")
        raise InvalidPriceLimitError

    await failing(build_message("/boom"))

    assert "Ошибка" in bot.send_message.await_args.args[1]


async def test_callback_guard_answers_and_notifies() -> None:
    """A failing callback is acknowledged and reported in the chat."""
    bot = build_bot()
    responder = ErrorResponder(ErrorRenderer())

    @guard_callback(bot, responder)
    async def failing(call: types.CallbackQuery) -> None:
        await bot.send_message(call.message.chat.id, "before")
        raise InvalidPriceLimitError

    await failing(build_callback("latest:btc_usd"))

    bot.answer_callback_query.assert_awaited_once()
    assert bot.send_message.await_count == 2


def test_usage_exception_messages_are_fixed() -> None:
    """Exception classes own their user-facing messages."""
    assert "Пустая команда" in str(EmptyCommandError())
    assert "history" in str(HistoryUsageError())
    assert "устарела" in str(InvalidCallbackTimestampError())


async def test_callback_guard_without_message_only_answers() -> None:
    """A callback without a message cannot send a chat reply."""
    bot = build_bot()
    responder = ErrorResponder(ErrorRenderer())

    @guard_callback(bot, responder)
    async def failing(call: types.CallbackQuery) -> None:
        await bot.send_message(call.id, "before")
        raise InvalidPriceLimitError

    call = build_callback("latest:btc_usd")
    call.message = None
    await failing(call)

    bot.answer_callback_query.assert_awaited_once()
