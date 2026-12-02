"""Tests for the native Telegram command menu."""

from unittest.mock import AsyncMock, Mock

from telebot.apihelper import ApiTelegramException
from telebot.types import BotCommand, MenuButtonCommands

from app.bots.telegram.core.menu import configure_menu
from tests.bots.telegram.helpers.builders import build_bot


async def test_configure_menu_publishes_commands_and_menu_button() -> None:
    """The menu publishes all user-facing commands and the command menu button."""
    bot = build_bot()
    bot.set_my_commands = AsyncMock(return_value=True)
    bot.set_chat_menu_button = AsyncMock(return_value=True)

    await configure_menu(bot)

    commands = bot.set_my_commands.await_args.args[0]
    assert [command.command for command in commands] == [
        "start",
        "latest",
        "prices",
        "by_date",
        "help",
    ]
    assert all(isinstance(command, BotCommand) for command in commands)
    menu_button = bot.set_chat_menu_button.await_args.kwargs["menu_button"]
    assert isinstance(menu_button, MenuButtonCommands)


async def test_configure_menu_is_best_effort() -> None:
    """A rejected menu update does not break bot startup."""
    bot = build_bot()
    bot.set_my_commands = AsyncMock(
        side_effect=ApiTelegramException(
            "setMyCommands",
            Mock(),
            {"error_code": 400, "description": "Bad Request"},
        )
    )
    bot.set_chat_menu_button = AsyncMock()

    await configure_menu(bot)

    bot.set_chat_menu_button.assert_not_awaited()
