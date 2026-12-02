"""Errors raised by the Telegram presentation layer."""

from app.bots.telegram.exceptions.errors import (
    BotConfigurationError,
    BotUsageError,
    EmptyCommandError,
    HistoryUsageError,
    InvalidCallbackTimestampError,
    InvalidPageError,
    MissingTickerError,
    PeriodUsageError,
    PriceUsageError,
    StaleCallbackError,
    TelegramBotError,
)

__all__ = [
    "BotConfigurationError",
    "BotUsageError",
    "EmptyCommandError",
    "HistoryUsageError",
    "InvalidCallbackTimestampError",
    "InvalidPageError",
    "MissingTickerError",
    "PeriodUsageError",
    "PriceUsageError",
    "StaleCallbackError",
    "TelegramBotError",
]
