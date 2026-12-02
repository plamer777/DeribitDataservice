"""Tests for thin Telegram event logging."""

import asyncio
import logging

import pytest
from telebot import types

from app.bots.telegram.guards.observability import log_callback, log_message
from tests.bots.telegram.helpers.factories import build_callback, build_message


async def test_log_message_logs_command_and_chat_id(caplog: pytest.LogCaptureFixture) -> None:
    """Message logging records command and chat id without the full text."""
    called = False

    @log_message
    async def handler(message: types.Message) -> None:
        nonlocal called
        called = True
        assert message.chat.id == 100
        await asyncio.sleep(0)

    with caplog.at_level(logging.INFO, logger="app.bots.telegram.guards.observability"):
        await handler(build_message("/latest btc_usd secret-text"))

    assert called
    assert "telegram message: chat_id=100 command=/latest" in caplog.text
    assert "secret-text" not in caplog.text


async def test_log_callback_logs_payload_and_chat_id(caplog: pytest.LogCaptureFixture) -> None:
    """Callback logging records technical payload and chat id."""
    called = False

    @log_callback
    async def handler(call: types.CallbackQuery) -> None:
        nonlocal called
        called = True
        assert call.data == "hist:btc_usd:2"
        await asyncio.sleep(0)

    with caplog.at_level(logging.INFO, logger="app.bots.telegram.guards.observability"):
        await handler(build_callback("hist:btc_usd:2"))

    assert called
    assert "telegram callback: chat_id=100 data=hist:btc_usd:2" in caplog.text
