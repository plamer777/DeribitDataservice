"""Deterministic Deribit client boundary double for application service tests."""

from collections.abc import Mapping
from typing import Any

from app.application.contracts.deribit import AbstractDeribitClient
from app.domain.ticker import IndexTicker

PayloadOutcome = dict[str, Any] | Exception


class FakeDeribitClient(AbstractDeribitClient):
    """Return scripted payloads or raise scripted boundary errors by ticker."""

    def __init__(self, outcomes: Mapping[IndexTicker, PayloadOutcome]) -> None:
        """Store outcomes without opening any HTTP resources."""
        self._outcomes = outcomes
        self.requests: list[IndexTicker] = []

    async def get_index_price(self, ticker: IndexTicker) -> dict[str, Any]:
        """Return the scripted outcome for exactly the requested ticker."""
        self.requests.append(ticker)
        outcome = self._outcomes[ticker]

        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def successful_index_price_payload(price: str) -> dict[str, Any]:
    """Build a successful Deribit JSON-RPC payload with an explicit price."""
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {"index_price": price},
    }
