"""Thin `/start` and `/help` event handlers."""

from telebot import types
from telebot.async_telebot import AsyncTeleBot

from app.bots.telegram.actions.commands.navigation import NavigationHandler
from app.bots.telegram.actions.errors import ErrorResponder
from app.bots.telegram.core.transport import send_reply
from app.bots.telegram.guards.errors import guard_message
from app.bots.telegram.guards.observability import log_message


def register(
    bot: AsyncTeleBot,
    navigation: NavigationHandler,
    responder: ErrorResponder,
) -> None:
    """Register navigation commands."""
    guard = guard_message(bot, responder)

    @bot.message_handler(commands=["start"])
    @log_message
    @guard
    async def start(message: types.Message) -> None:
        await send_reply(bot, message.chat.id, navigation.start())

    @bot.message_handler(commands=["help"])
    @log_message
    @guard
    async def help_command(message: types.Message) -> None:
        await send_reply(bot, message.chat.id, navigation.help())
