"""Tests for Telegram command argument parsing."""

import pytest

from app.application.exceptions import UnsupportedPriceTickerError
from app.bots.telegram.exceptions import (
    BotUsageError,
    EmptyCommandError,
    HistoryUsageError,
    PeriodUsageError,
    StaleCallbackError,
)
from app.bots.telegram.parsing.callbacks import parse_callback_timestamp
from app.bots.telegram.parsing.commands import (
    parse_history_arguments,
    parse_page,
    parse_period_arguments,
    parse_price_arguments,
    parse_ticker,
    split_command,
)
from app.domain.ticker import IndexTicker


def test_split_command_strips_bot_username_and_arguments() -> None:
    """Commands with @botusername are normalized."""
    command, args = split_command("/price@my_bot BTC_USD")

    assert command == "/price"
    assert args == ["BTC_USD"]


def test_parse_ticker_normalizes_case_and_whitespace() -> None:
    """Ticker parsing uses the domain enum normalization."""
    assert parse_ticker(" BTC_USD ") == IndexTicker.BTC_USD


@pytest.mark.parametrize("raw", [None, "", "   "])
def test_parse_ticker_requires_a_value(raw: str | None) -> None:
    """Missing ticker is a usage error."""
    with pytest.raises(BotUsageError):
        parse_ticker(raw)


def test_parse_ticker_rejects_unsupported_value() -> None:
    """Unknown ticker is translated into an application error."""
    with pytest.raises(UnsupportedPriceTickerError):
        parse_ticker("doge")


@pytest.mark.parametrize("raw", ["0", "-1", "abc"])
def test_parse_page_rejects_invalid_values(raw: str) -> None:
    """Page must be a positive integer."""
    with pytest.raises(BotUsageError):
        parse_page(raw)


def test_parse_price_arguments_allows_keyboard_and_value() -> None:
    """Price accepts no ticker (keyboard) or exactly one ticker."""
    assert parse_price_arguments([]) is None
    assert parse_price_arguments(["btc_usd"]) == IndexTicker.BTC_USD

    with pytest.raises(BotUsageError):
        parse_price_arguments(["btc_usd", "eth_usd"])


def test_parse_history_arguments_supports_optional_page() -> None:
    """History parses an optional ticker and page."""
    assert parse_history_arguments([]) == (None, 1)
    assert parse_history_arguments(["eth_usd", "2"]) == (IndexTicker.ETH_USD, 2)


def test_parse_period_arguments_defaults_end_to_start() -> None:
    """One date means the whole day."""
    ticker, date_from, date_to = parse_period_arguments(["btc_usd", "2024-05-01"])

    assert ticker == IndexTicker.BTC_USD
    assert date_from == "2024-05-01"
    assert date_to == "2024-05-01"

    with pytest.raises(BotUsageError):
        parse_period_arguments(["btc_usd"])


def test_parse_callback_timestamp_rejects_invalid_and_negative() -> None:
    """Callback timestamps must be non-negative integers."""
    assert parse_callback_timestamp("1714521600") == 1_714_521_600
    with pytest.raises(StaleCallbackError):
        parse_callback_timestamp("abc")
    with pytest.raises(StaleCallbackError):
        parse_callback_timestamp("-1")


def test_command_parser_rejects_empty_and_extra_arguments() -> None:
    """Empty commands and extra arguments are usage errors."""
    with pytest.raises(EmptyCommandError):
        split_command("")
    with pytest.raises(HistoryUsageError):
        parse_history_arguments(["btc_usd", "1", "extra"])
    with pytest.raises(PeriodUsageError):
        parse_period_arguments(["btc_usd", " "])
