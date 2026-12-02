"""Tests for Telegram bot construction and handler registration."""

import pytest
from pydantic import SecretStr

from app.bots.telegram.core.bot_factory import create_bot
from app.bots.telegram.exceptions import BotConfigurationError
from tests.bots.telegram.helpers.builders import build_query_container, build_settings


def test_create_bot_registers_handlers_with_html_mode() -> None:
    """The factory builds an HTML bot with message and callback handlers."""
    bot = create_bot(build_query_container(), build_settings(SecretStr("123:abc")))

    assert bot.parse_mode == "HTML"
    assert bot.message_handlers
    assert bot.callback_query_handlers


def test_create_bot_rejects_missing_token() -> None:
    """The factory fails fast without a token."""
    with pytest.raises(BotConfigurationError):
        create_bot(build_query_container(), build_settings(None))
