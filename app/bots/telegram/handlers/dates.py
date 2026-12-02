"""Thin `/by_date` event handler."""

from telebot import types
from telebot.async_telebot import AsyncTeleBot

from app.bots.telegram.actions.commands.period import PricesByDateHandler
from app.bots.telegram.actions.errors import ErrorResponder
from app.bots.telegram.core.transport import send_reply
from app.bots.telegram.guards.errors import guard_message
from app.bots.telegram.guards.observability import log_message
from app.bots.telegram.parsing.commands import split_command


def register(
    bot: AsyncTeleBot,
    period: PricesByDateHandler,
    responder: ErrorResponder,
) -> None:
    """Register the by-date command."""
    guard = guard_message(bot, responder)

    @bot.message_handler(commands=["by_date"])
    @log_message
    @guard
    async def by_date(message: types.Message) -> None:
        _, args = split_command(message.text or "")
        await send_reply(bot, message.chat.id, await period.handle(args))
