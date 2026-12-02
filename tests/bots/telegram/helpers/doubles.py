"""Telegram handler registration doubles."""

from collections.abc import Awaitable, Callable
from typing import Any
from unittest.mock import AsyncMock


class FakeBot:
    """Capture registered handlers and record outgoing calls."""

    def __init__(self) -> None:
        self.message_handlers: list[Callable[..., Awaitable[None]]] = []
        self.callback_handlers: list[Callable[..., Awaitable[None]]] = []
        self.send_message = AsyncMock()
        self.answer_callback_query = AsyncMock()

    def message_handler(self, **_kwargs: Any) -> Callable[[Any], Any]:
        def decorator(handler: Callable[..., Awaitable[None]]) -> Callable[..., Awaitable[None]]:
            self.message_handlers.append(handler)
            return handler

        return decorator

    def callback_query_handler(self, **_kwargs: Any) -> Callable[[Any], Any]:
        def decorator(handler: Callable[..., Awaitable[None]]) -> Callable[..., Awaitable[None]]:
            self.callback_handlers.append(handler)
            return handler

        return decorator
