"""Telegram bot entrypoint and process lifecycle."""

import asyncio
import logging

from telebot.apihelper import ApiTelegramException

from app.bots.telegram.core.bot_factory import create_bot
from app.bots.telegram.core.container import TelegramBotContainer
from app.bots.telegram.core.menu import configure_menu
from app.core.logging import configure_logging
from app.core.settings import Settings, get_settings

logger = logging.getLogger(__name__)


async def run_bot(settings: Settings | None = None) -> int:
    """Run polling until shutdown and return the process exit code.

    Args:
        settings: Optional settings override for tests.

    Returns:
        `0` when the bot is disabled or stopped cleanly, `1` for an invalid
        Telegram token.
    """
    config = settings or get_settings()
    token = config.TELEGRAM_BOT_TOKEN
    if token is None or not token.get_secret_value().strip():
        logger.warning("telegram bot disabled: TELEGRAM_BOT_TOKEN is not set")
        return 0

    container = TelegramBotContainer(config)
    container.start()
    bot = create_bot(container, config)

    try:
        await bot.get_me()
        await configure_menu(bot)
        await bot.infinity_polling(
            timeout=config.TELEGRAM_POLLING_TIMEOUT_SECONDS,
            allowed_updates=["message", "callback_query"],
        )
    except ApiTelegramException as error:
        if error.error_code in (401, 404):
            logger.warning("telegram bot token is invalid: %s", error.description)
            return 1
        raise
    finally:
        try:
            await bot.close_session()
        finally:
            await container.stop()

    return 0


def main() -> None:
    """Configure logging and run the bot in a fresh event loop."""
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    raise SystemExit(asyncio.run(run_bot(settings)))


if __name__ == "__main__":
    main()
