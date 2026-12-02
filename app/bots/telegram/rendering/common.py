"""Shared formatting helpers for Telegram messages."""

from datetime import UTC, datetime
from decimal import Decimal


def format_price(price: Decimal) -> str:
    """Render a Decimal as readable fixed-point text without trailing zeros.

    `format(price, "f")` keeps the value in fixed-point notation, so very large
    or very small numbers are never rendered as `1E+3`/`1E-3`. Trailing zeros
    are then removed for display only; the stored Decimal is not modified.

    Examples:
        >>> format_price(Decimal("60059.330000000000"))
        '60059.33'
        >>> format_price(Decimal("100.00"))
        '100'
        >>> format_price(Decimal("5"))
        '5'
        >>> format_price(Decimal("0.000100"))
        '0.0001'

    Args:
        price: Price value from an application response.

    Returns:
        Human-readable price text.
    """
    text = format(price, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def format_timestamp(timestamp: int) -> str:
    """Render UNIX seconds as a readable UTC timestamp.

    Examples:
        >>> format_timestamp(1_796_214_831)
        '2026-12-02 12:33:51 UTC'

    Args:
        timestamp: UNIX seconds UTC.

    Returns:
        Timestamp in `YYYY-MM-DD HH:MM:SS UTC` format.
    """
    return datetime.fromtimestamp(timestamp, UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


def page_count(total: int, page_size: int) -> int:
    """Return the number of pages needed to show `total` records.

    The calculation is equivalent to `ceil(total / page_size)`, but uses
    integer arithmetic only: `divmod` gives full pages and the remainder, and
    a non-zero remainder adds one more page.

    Examples with `page_size = 5`:
        >>> page_count(0, 5)
        0
        >>> page_count(1, 5)
        1
        >>> page_count(5, 5)
        1
        >>> page_count(6, 5)
        2
        >>> page_count(10, 5)
        2
        >>> page_count(11, 5)
        3

    Args:
        total: Total number of records.
        page_size: Maximum number of records per page.

    Returns:
        Number of pages; `0` when there are no records.
    """
    if total <= 0:
        return 0

    pages, remainder = divmod(total, page_size)
    return pages + (1 if remainder else 0)


def format_period_boundary(timestamp: int) -> str:
    """Render a period boundary as a short human-readable UTC value.

    Examples:
        >>> format_period_boundary(1_796_214_831)
        '02.12.2026 12:33'

    Args:
        timestamp: UNIX seconds UTC.

    Returns:
        Boundary in `DD.MM.YYYY HH:MM` format.
    """
    return datetime.fromtimestamp(timestamp, UTC).strftime("%d.%m.%Y %H:%M")


def format_period_range(start_timestamp: int, end_timestamp: int) -> str:
    """Render an inclusive period as a readable UTC range.

    Examples:
        >>> format_period_range(1_796_214_831, 1_796_218_431)
        '02.12.2026 12:33 — 02.12.2026 13:33 UTC'

    Args:
        start_timestamp: Inclusive period start in UNIX seconds UTC.
        end_timestamp: Inclusive period end in UNIX seconds UTC.

    Returns:
        Human-readable period label.
    """
    return (
        f"{format_period_boundary(start_timestamp)} — "
        f"{format_period_boundary(end_timestamp)} UTC"
    )
