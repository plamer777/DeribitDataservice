"""Parsing of Telegram command text and arguments."""

from app.application.exceptions import UnsupportedPriceTickerError
from app.bots.telegram.exceptions import (
    EmptyCommandError,
    HistoryUsageError,
    InvalidPageError,
    MissingTickerError,
    PeriodUsageError,
    PriceUsageError,
)
from app.domain.ticker import IndexTicker


def split_command(text: str) -> tuple[str, list[str]]:
    """Split command text into a normalized command and its arguments."""
    parts = text.strip().split()
    if not parts:
        raise EmptyCommandError

    command = parts[0].split("@", maxsplit=1)[0].lower()
    return command, parts[1:]


def parse_ticker(raw: str | None) -> IndexTicker:
    """Parse a required ticker argument.

    Raises:
        BotUsageError: The argument is missing.
        UnsupportedPriceTickerError: The ticker is outside the supported enum.
    """
    if raw is None or not raw.strip():
        raise MissingTickerError

    try:
        return IndexTicker(raw)
    except ValueError as exc:
        raise UnsupportedPriceTickerError(raw) from exc


def parse_page(raw: str | None, *, default: int = 1) -> int:
    """Parse an optional positive page number."""
    if raw is None:
        return default

    try:
        page = int(raw)
    except ValueError as exc:
        raise InvalidPageError from exc

    if page < 1:
        raise InvalidPageError

    return page


def parse_price_arguments(args: list[str]) -> IndexTicker | None:
    """Parse `/price` arguments; no ticker means the keyboard should be shown."""
    if len(args) > 1:
        raise PriceUsageError
    if not args:
        return None

    return parse_ticker(args[0])


def parse_history_arguments(args: list[str]) -> tuple[IndexTicker | None, int]:
    """Parse `/history` arguments; no ticker means the keyboard should be shown."""
    if len(args) > 2:
        raise HistoryUsageError

    ticker = parse_ticker(args[0]) if args else None
    page = parse_page(args[1] if len(args) > 1 else None)

    return ticker, page


def parse_period_arguments(args: list[str]) -> tuple[IndexTicker, str, str]:
    """Parse `/by_date` arguments; a single date means the whole day."""
    if len(args) < 2 or len(args) > 3:
        raise PeriodUsageError

    ticker = parse_ticker(args[0])
    date_from = args[1].strip()
    date_to = args[2].strip() if len(args) == 3 else date_from

    if not date_from or not date_to:
        raise PeriodUsageError

    return ticker, date_from, date_to
