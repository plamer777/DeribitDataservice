"""Errors raised by the Telegram presentation layer."""


class TelegramBotError(ValueError):
    """Base error for invalid bot configuration or command input."""


class BotUsageError(TelegramBotError):
    """A command was called with missing or invalid arguments."""


class EmptyCommandError(BotUsageError):
    """The message does not contain a command."""

    def __init__(self) -> None:
        super().__init__("Пустая команда")


class MissingTickerError(BotUsageError):
    """A required ticker argument is missing."""

    def __init__(self) -> None:
        super().__init__("Укажите тикер: btc_usd или eth_usd")


class InvalidPageError(BotUsageError):
    """The page number is not a positive integer."""

    def __init__(self) -> None:
        super().__init__("Страница должна быть положительным числом")


class PriceUsageError(BotUsageError):
    """The `/price` command has invalid arguments."""

    def __init__(self) -> None:
        super().__init__("Использование: /price [btc_usd|eth_usd]")


class HistoryUsageError(BotUsageError):
    """The `/history` command has invalid arguments."""

    def __init__(self) -> None:
        super().__init__("Использование: /history [btc_usd|eth_usd] [страница]")


class PeriodUsageError(BotUsageError):
    """The `/by_date` command has invalid arguments."""

    def __init__(self) -> None:
        super().__init__(
            "Использование: /by_date <btc_usd|eth_usd> <date_from> [date_to]\n"
            "Пример: /by_date btc_usd 2024-05-01 2024-05-02"
        )


class StaleCallbackError(BotUsageError):
    """The inline callback data is unknown or outdated."""

    def __init__(self) -> None:
        super().__init__("Кнопка устарела. Используйте /start.")


class InvalidCallbackTimestampError(BotUsageError):
    """The inline callback contains an invalid UNIX timestamp."""

    def __init__(self) -> None:
        super().__init__("Кнопка устарела. Используйте /start.")


class BotConfigurationError(TelegramBotError):
    """The bot cannot start with the current configuration."""

    def __init__(self) -> None:
        super().__init__("TELEGRAM_BOT_TOKEN is not set")
