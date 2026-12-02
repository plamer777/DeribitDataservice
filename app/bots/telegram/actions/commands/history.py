"""Action for `/history` and history callbacks."""

from app.bots.telegram.core.context import TelegramBotContext
from app.bots.telegram.keyboards.prices import history_keyboard, ticker_actions_keyboard
from app.bots.telegram.parsing.commands import parse_history_arguments
from app.bots.telegram.rendering.common import page_count
from app.bots.telegram.rendering.history import HistoryRenderer
from app.bots.telegram.schemas.replies import BotReply
from app.domain.ticker import IndexTicker


class HistoryHandler:
    """Fetch and render one history page."""

    def __init__(self, context: TelegramBotContext, renderer: HistoryRenderer) -> None:
        """Store dependencies for the history action."""
        self._context = context
        self._renderer = renderer

    async def handle(self, args: list[str]) -> BotReply:
        """Return a history reply or the ticker selector."""
        ticker, page = parse_history_arguments(args)
        if ticker is None:
            return BotReply(
                text="Выберите тикер для истории:",
                keyboard=ticker_actions_keyboard(),
            )

        return await self.handle_page(ticker, page)

    async def handle_page(self, ticker: IndexTicker, page: int) -> BotReply:
        """Return one history page for an explicit ticker.

        Out-of-range pages are clamped to the available range so a stale
        callback cannot navigate to a non-existent page.
        """
        total = await self._context.query_service.count_history(ticker)
        total_pages = page_count(total, self._context.page_size)
        effective_page = min(max(page, 1), total_pages) if total_pages else 1
        offset = (effective_page - 1) * self._context.page_size
        records = await self._context.query_service.get_history(
            ticker,
            limit=self._context.page_size,
            offset=offset,
        )

        return BotReply(
            text=self._renderer.render(
                ticker,
                records,
                page=effective_page,
                total=total,
                page_size=self._context.page_size,
            ),
            keyboard=history_keyboard(
                ticker,
                page=effective_page,
                total_pages=total_pages,
            ),
        )
