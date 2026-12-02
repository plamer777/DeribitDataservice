"""Tests for the Telegram transport helper."""

from unittest.mock import AsyncMock

from telebot.types import InlineKeyboardMarkup

from app.bots.telegram.core.transport import send_reply
from app.bots.telegram.schemas.replies import BotReply
from tests.bots.telegram.helpers.builders import build_bot


async def test_send_reply_uses_html_and_keyboard() -> None:
    """Replies are sent as HTML with the action keyboard."""
    bot = build_bot()
    bot.send_message = AsyncMock()
    keyboard = InlineKeyboardMarkup([])

    await send_reply(bot, 42, BotReply(text="<b>ok</b>", keyboard=keyboard))

    bot.send_message.assert_awaited_once_with(
        42,
        "<b>ok</b>",
        parse_mode="HTML",
        reply_markup=keyboard,
    )
