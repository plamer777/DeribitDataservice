"""Renderer for one ticker price."""

from html import escape

from app.bots.telegram.rendering.common import format_price, format_timestamp
from app.domain.ticker import IndexTicker
from app.schemas.prices import PriceRecordResponse


class PriceRenderer:
    """Render the latest observation for one ticker."""

    def render(self, ticker: IndexTicker, record: PriceRecordResponse | None) -> str:
        """Render one ticker price or a friendly empty message."""
        label = escape(ticker.value.upper())
        if record is None:
            return f"<b>{label}</b>\nДанных пока нет."

        return (
            f"<b>{label}</b>\n"
            f"Цена: <code>{format_price(record.price)}</code>\n"
            f"Время: <code>{format_timestamp(record.timestamp)}</code>"
        )
