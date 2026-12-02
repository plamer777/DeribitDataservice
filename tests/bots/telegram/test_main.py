"""Tests for the bot process lifecycle."""

from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import SecretStr
from telebot.apihelper import ApiTelegramException

from app.bots.telegram import main as bot_main
from tests.bots.telegram.helpers.builders import build_settings


async def test_run_bot_fails_without_token() -> None:
    """An explicitly enabled bot fails without a token."""
    assert await bot_main.run_bot(build_settings(None)) == 2


async def test_run_bot_starts_polling_and_closes_resources(monkeypatch) -> None:
    """A configured bot polls and closes bot/container resources."""
    container = Mock()
    container.stop = AsyncMock()
    bot = Mock()
    bot.get_me = AsyncMock()
    bot.infinity_polling = AsyncMock()
    bot.close_session = AsyncMock()
    menu = AsyncMock()

    monkeypatch.setattr(bot_main, "configure_menu", menu)
    monkeypatch.setattr(bot_main, "TelegramBotContainer", lambda _settings: container)
    monkeypatch.setattr(bot_main, "create_bot", lambda _current_container, _settings: bot)

    assert await bot_main.run_bot(build_settings(SecretStr("123:abc"))) == 0

    container.start.assert_called_once_with()
    bot.get_me.assert_awaited_once_with()
    menu.assert_awaited_once_with(bot)
    bot.infinity_polling.assert_awaited_once()
    bot.close_session.assert_awaited_once_with()
    container.stop.assert_awaited_once_with()


async def test_run_bot_returns_one_for_invalid_token(monkeypatch) -> None:
    """Telegram 401 is a configuration error, not a restart loop."""
    container = Mock()
    container.stop = AsyncMock()
    bot = Mock()
    bot.get_me = AsyncMock(
        side_effect=ApiTelegramException(
            "getMe",
            Mock(),
            {"error_code": 401, "description": "Unauthorized"},
        )
    )
    bot.close_session = AsyncMock()

    monkeypatch.setattr(bot_main, "TelegramBotContainer", lambda _settings: container)
    monkeypatch.setattr(bot_main, "create_bot", lambda _current_container, _settings: bot)

    assert await bot_main.run_bot(build_settings(SecretStr("123:abc"))) == 2
    bot.close_session.assert_awaited_once_with()
    container.stop.assert_awaited_once_with()


async def test_run_bot_reraises_non_auth_telegram_error(monkeypatch) -> None:
    """A non-auth Telegram error is not converted into a clean exit."""
    container = Mock()
    container.stop = AsyncMock()
    bot = Mock()
    bot.get_me = AsyncMock(
        side_effect=ApiTelegramException(
            "getMe",
            Mock(),
            {"error_code": 500, "description": "Internal Server Error"},
        )
    )
    bot.close_session = AsyncMock()

    monkeypatch.setattr(bot_main, "TelegramBotContainer", lambda _settings: container)
    monkeypatch.setattr(bot_main, "create_bot", lambda _container, _settings: bot)

    with pytest.raises(ApiTelegramException):
        await bot_main.run_bot(build_settings(SecretStr("123:abc")))


def test_main_configures_logging_and_exits(monkeypatch) -> None:
    """The entrypoint configures logging and runs the bot in a fresh loop."""
    settings = build_settings(None)
    monkeypatch.setattr(bot_main, "get_settings", lambda: settings)
    configured: list[str] = []
    monkeypatch.setattr(bot_main, "configure_logging", configured.append)
    def fake_run(coro: object) -> int:
        coro.close()
        return 0

    monkeypatch.setattr(bot_main.asyncio, "run", fake_run)

    bot_main.main()

    assert configured == [settings.LOG_LEVEL]


def test_main_retries_transient_startup_failures(monkeypatch) -> None:
    """Transient startup failures are retried three times with a delay."""
    settings = build_settings(None)
    monkeypatch.setattr(bot_main, "get_settings", lambda: settings)
    monkeypatch.setattr(bot_main, "configure_logging", lambda _level: None)
    results = iter([1, 1, 0])
    sleeps: list[float] = []

    def fake_run(coro: object) -> int:
        coro.close()
        return next(results)

    monkeypatch.setattr(bot_main.asyncio, "run", fake_run)
    monkeypatch.setattr(bot_main.time, "sleep", sleeps.append)

    bot_main.main()

    assert sleeps == [5.0, 5.0]


def test_main_does_not_retry_configuration_error(monkeypatch) -> None:
    """Missing/invalid token is a configuration error and is not retried."""
    settings = build_settings(None)
    monkeypatch.setattr(bot_main, "get_settings", lambda: settings)
    monkeypatch.setattr(bot_main, "configure_logging", lambda _level: None)
    calls = 0

    def fake_run(coro: object) -> int:
        nonlocal calls
        calls += 1
        coro.close()
        return 2

    monkeypatch.setattr(bot_main.asyncio, "run", fake_run)

    with pytest.raises(SystemExit) as exit_info:
        bot_main.main()

    assert exit_info.value.code == 2
    assert calls == 1
