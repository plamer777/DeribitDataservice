"""Renderer for date-range pages."""

from collections.abc import Sequence
from html import escape

from app.bots.telegram.rendering.common import format_price, format_timestamp, page_count
from app.domain.ticker import IndexTicker
from app.schemas.prices import PriceRecordResponse


class PeriodRenderer:
    """Render one inclusive date-range page."""

    def render(
        self,
        ticker: IndexTicker,
        records: Sequence[PriceRecordResponse],
        *,
        period: str,
        page: int,
        total: int,
        page_size: int,
    ) -> str:
        """Render period records with pagination metadata."""
        label = escape(ticker.value.upper())
        period_text = escape(period)
        if not records:
            return f"<b>{label} · {period_text}</b>\nЗа этот период данных нет."

        pages = page_count(total, page_size)
        lines = [
            f"<b>{label} · {period_text}</b>",
            f"Страница {page}/{pages} · всего {total}",
        ]
        lines.extend(
            f"<code>{format_timestamp(record.timestamp)}</code> — "
            f"<code>{format_price(record.price)}</code>"
            for record in records
        )
        return "\n".join(lines)
