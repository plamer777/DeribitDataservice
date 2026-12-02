"""Application-level contract for fetching Deribit index price payloads."""

from abc import ABC, abstractmethod
from typing import Any

from app.domain.ticker import IndexTicker


class AbstractDeribitClient(ABC):
    """Boundary required by application use cases from the Deribit integration."""

    @abstractmethod
    async def get_index_price(self, ticker: IndexTicker) -> dict[str, Any]:
        """Fetch the raw decoded payload for one supported index ticker."""
