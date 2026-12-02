"""Action for `/by_date` and period callbacks."""

from app.application.validation.period import PeriodBoundary, PeriodResolver
from app.bots.telegram.core.context import TelegramBotContext
from app.bots.telegram.keyboards.prices import period_keyboard
from app.bots.telegram.parsing.commands import parse_period_arguments
from app.bots.telegram.rendering.common import format_period_range, page_count
from app.bots.telegram.rendering.period import PeriodRenderer
from app.bots.telegram.schemas.replies import BotReply
from app.domain.ticker import IndexTicker


class PricesByDateHandler:
    """Fetch and render one inclusive date-range page."""

    def __init__(self, context: TelegramBotContext, renderer: PeriodRenderer) -> None:
        """Store dependencies for the period action."""
        self._context = context
        self._renderer = renderer

    async def handle(self, args: list[str]) -> BotReply:
        """Return the first page for command arguments."""
        ticker, date_from, date_to = parse_period_arguments(args)
        return await self.handle_page(
            ticker,
            page=1,
            start=date_from,
            end=date_to,
            period=f"{date_from} — {date_to}",
        )

    async def handle_page(
        self,
        ticker: IndexTicker,
        *,
        page: int,
        start: PeriodBoundary,
        end: PeriodBoundary,
        period: str | None = None,
    ) -> BotReply:
        """Return one period page for explicit human-readable boundaries."""
        start_timestamp, end_timestamp = PeriodResolver().resolve(start=start, end=end)
        total = await self._context.query_service.count_by_period(
            ticker,
            start=start,
            end=end,
        )
        total_pages = page_count(total, self._context.page_size)
        effective_page = min(max(page, 1), total_pages) if total_pages else 1
        offset = (effective_page - 1) * self._context.page_size
        records = await self._context.query_service.get_by_period(
            ticker,
            start=start,
            end=end,
            limit=self._context.page_size,
            offset=offset,
        )
        period_text = period or format_period_range(start_timestamp, end_timestamp)

        return BotReply(
            text=self._renderer.render(
                ticker,
                records,
                period=period_text,
                page=effective_page,
                total=total,
                page_size=self._context.page_size,
            ),
            keyboard=period_keyboard(
                ticker,
                page=effective_page,
                total_pages=total_pages,
                start_timestamp=start_timestamp,
                end_timestamp=end_timestamp,
            ),
        )
