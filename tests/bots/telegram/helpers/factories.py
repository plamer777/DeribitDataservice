"""Factories for Telegram handler test doubles."""

from decimal import Decimal
from typing import Any
from unittest.mock import Mock

from app.domain.ticker import IndexTicker
from app.schemas.prices import PriceRecordResponse


def build_message(text: str, chat_id: int = 100) -> Any:
    """Build a message double with text and chat id."""
    message = Mock()
    message.text = text
    message.chat.id = chat_id
    return message


def build_callback(data: str, chat_id: int = 100) -> Any:
    """Build a callback-query double with data and message chat id."""
    call = Mock()
    call.id = "callback-id"
    call.data = data
    call.message.chat.id = chat_id
    return call


def build_record(
    ticker: IndexTicker = IndexTicker.BTC_USD,
    price: Decimal = Decimal("60059.33"),
    timestamp: int = 1_796_214_831,
) -> PriceRecordResponse:
    """Build a price response schema with observable values."""
    return PriceRecordResponse(ticker=ticker, price=price, timestamp=timestamp)
