"""Action for `/price`."""

from app.bots.telegram.core.context import TelegramBotContext
from app.bots.telegram.keyboards.prices import ticker_only_keyboard
from app.bots.telegram.parsing.commands import parse_price_arguments
from app.bots.telegram.rendering.price import PriceRenderer
from app.bots.telegram.schemas.replies import BotReply
from app.domain.ticker import IndexTicker


class PriceHandler:
    """Fetch and render the latest price for one ticker."""

    def __init__(self, context: TelegramBotContext, renderer: PriceRenderer) -> None:
        """Store dependencies for the price action."""
        self._context = context
        self._renderer = renderer

    async def handle(self, args: list[str]) -> BotReply:
        """Return a price reply or the ticker selector."""
        ticker = parse_price_arguments(args)
        if ticker is None:
            return BotReply(text="Выберите тикер:", keyboard=ticker_only_keyboard())

        return await self.handle_ticker(ticker)

    async def handle_ticker(self, ticker: IndexTicker) -> BotReply:
        """Return the latest price for an explicit ticker."""
        record = await self._context.query_service.get_latest(ticker)
        return BotReply(text=self._renderer.render(ticker, record))
