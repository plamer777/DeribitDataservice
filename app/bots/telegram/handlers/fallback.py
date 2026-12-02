"""Thin fallback event handlers."""

from telebot import types
from telebot.async_telebot import AsyncTeleBot

from app.bots.telegram.actions.commands.fallback import FallbackHandler
from app.bots.telegram.actions.errors import ErrorResponder
from app.bots.telegram.core.transport import send_reply
from app.bots.telegram.guards.errors import guard_message
from app.bots.telegram.guards.observability import log_message


def register(
    bot: AsyncTeleBot,
    fallback: FallbackHandler,
    responder: ErrorResponder,
) -> None:
    """Register text and media fallbacks."""
    guard = guard_message(bot, responder)

    @bot.message_handler(func=lambda _message: True)
    @log_message
    @guard
    async def unknown_text(message: types.Message) -> None:
        await send_reply(bot, message.chat.id, fallback.unknown_text(message.text or ""))

    @bot.message_handler(
        func=lambda _message: True,
        content_types=[
            "audio",
            "photo",
            "voice",
            "video",
            "document",
            "sticker",
            "video_note",
            "animation",
            "location",
            "contact",
            "poll",
            "dice",
        ],
    )
    @log_message
    @guard
    async def unsupported_content(message: types.Message) -> None:
        await send_reply(bot, message.chat.id, fallback.unsupported_content())
