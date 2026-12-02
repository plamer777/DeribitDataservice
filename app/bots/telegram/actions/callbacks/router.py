"""Routing of inline callback actions."""

from collections.abc import Awaitable, Callable

from app.bots.telegram.actions.commands.history import HistoryHandler
from app.bots.telegram.actions.commands.period import PricesByDateHandler
from app.bots.telegram.actions.commands.price import PriceHandler
from app.bots.telegram.exceptions import StaleCallbackError
from app.bots.telegram.parsing.callbacks import parse_callback_timestamp
from app.bots.telegram.parsing.commands import parse_page, parse_ticker
from app.bots.telegram.schemas.replies import BotReply


class CallbackRouter:
    """Dispatch callback data to the matching price action."""

    def __init__(
        self,
        price_handler: PriceHandler,
        history_handler: HistoryHandler,
        period_handler: PricesByDateHandler,
    ) -> None:
        """Store the actions used by callback buttons."""
        self._price_handler = price_handler
        self._history_handler = history_handler
        self._period_handler = period_handler
        self._command_handlers: dict[
            str,
            tuple[int, Callable[[list[str]], Awaitable[BotReply]]],
        ] = {
            "latest": (2, self._handle_latest),
            "hist": (3, self._handle_history),
            "range": (5, self._handle_period),
        }

    async def handle(self, data: str) -> BotReply:
        """Return the reply for one callback payload."""
        parts = data.split(":")
        command = parts[0]
        entry = self._command_handlers.get(command)
        if entry is None:
            raise StaleCallbackError

        expected_parts, handler = entry
        if len(parts) != expected_parts:
            raise StaleCallbackError

        return await handler(parts)

    async def _handle_latest(self, parts: list[str]) -> BotReply:
        """The handler to process the latest command for received fallback"""
        return await self._price_handler.handle_ticker(parse_ticker(parts[1]))

    async def _handle_history(self, parts: list[str]) -> BotReply:
        """The handler to process the history command for received fallback"""
        ticker = parse_ticker(parts[1])
        page = parse_page(parts[2])
        return await self._history_handler.handle_page(ticker, page)

    async def _handle_period(self, parts: list[str]) -> BotReply:
        """The handler to process the period command for received fallback"""
        ticker = parse_ticker(parts[1])
        page = parse_page(parts[2])
        return await self._period_handler.handle_page(
            ticker,
            page=page,
            start=parse_callback_timestamp(parts[3]),
            end=parse_callback_timestamp(parts[4]),
        )
