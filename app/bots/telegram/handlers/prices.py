"""Thin latest/prices event handlers."""

from telebot import types
from telebot.async_telebot import AsyncTeleBot

from app.bots.telegram.actions.commands.history import HistoryHandler
from app.bots.telegram.actions.commands.price import PriceHandler
from app.bots.telegram.actions.errors import ErrorResponder
from app.bots.telegram.core.transport import send_reply
from app.bots.telegram.guards.errors import guard_message
from app.bots.telegram.guards.observability import log_message
from app.bots.telegram.parsing.commands import split_command


def register(
    bot: AsyncTeleBot,
    price: PriceHandler,
    history: HistoryHandler,
    responder: ErrorResponder,
) -> None:
    """Register latest/prices commands."""
    guard = guard_message(bot, responder)

    @bot.message_handler(commands=["latest"])
    @log_message
    @guard
    async def price_command(message: types.Message) -> None:
        _, args = split_command(message.text or "")
        await send_reply(bot, message.chat.id, await price.handle(args))

    @bot.message_handler(commands=["prices"])
    @log_message
    @guard
    async def prices_command(message: types.Message) -> None:
        _, args = split_command(message.text or "")
        await send_reply(bot, message.chat.id, await history.handle(args))
