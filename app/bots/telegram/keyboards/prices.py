"""Inline keyboards for price commands and pagination."""

from telebot.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.domain.ticker import IndexTicker


def ticker_actions_keyboard() -> InlineKeyboardMarkup:
    """Build one row per supported ticker with latest/history actions."""
    rows = [
        [
            InlineKeyboardButton(
                text=f"{ticker.value.upper()} цена",
                callback_data=f"latest:{ticker.value}",
            ),
            InlineKeyboardButton(
                text=f"{ticker.value.upper()} история",
                callback_data=f"hist:{ticker.value}:1",
            ),
        ]
        for ticker in IndexTicker
    ]
    return InlineKeyboardMarkup(rows)


def ticker_only_keyboard() -> InlineKeyboardMarkup:
    """Build a ticker selector for the latest-price action."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    text=ticker.value.upper(),
                    callback_data=f"latest:{ticker.value}",
                )
            ]
            for ticker in IndexTicker
        ]
    )


def history_keyboard(
    ticker: IndexTicker,
    *,
    page: int,
    total_pages: int,
) -> InlineKeyboardMarkup | None:
    """Build previous/next buttons for a history page."""
    buttons = _pagination_buttons(
        prefix=f"hist:{ticker.value}",
        page=page,
        total_pages=total_pages,
    )
    return InlineKeyboardMarkup([buttons]) if buttons else None


def period_keyboard(
    ticker: IndexTicker,
    *,
    page: int,
    total_pages: int,
    start_timestamp: int,
    end_timestamp: int,
) -> InlineKeyboardMarkup | None:
    """Build previous/next buttons for a period page."""
    prefix = f"range:{ticker.value}:{start_timestamp}:{end_timestamp}"
    buttons = _pagination_buttons(prefix=prefix, page=page, total_pages=total_pages)
    return InlineKeyboardMarkup([buttons]) if buttons else None


def _pagination_buttons(
    *,
    prefix: str,
    page: int,
    total_pages: int,
) -> list[InlineKeyboardButton]:
    if total_pages <= 1:
        return []

    buttons: list[InlineKeyboardButton] = []
    if page > 1:
        buttons.append(
            InlineKeyboardButton(
                text="◀",
                callback_data=f"{prefix}:{page - 1}",
            )
        )
    if page < total_pages:
        buttons.append(
            InlineKeyboardButton(
                text="▶",
                callback_data=f"{prefix}:{page + 1}",
            )
        )
    return buttons
