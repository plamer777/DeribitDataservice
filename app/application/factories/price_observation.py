"""Construction of price observations with their capture timestamp."""

import time
from collections.abc import Callable
from decimal import Decimal

from app.domain.ticker import IndexTicker
from app.infrastructure.database.models.price_history import PriceHistory


class PriceObservationFactory:
    """Build a persistable observation, stamping the moment it is recorded."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        """Store the UNIX time source used to timestamp observations.

        Args:
            clock: Time source; injectable so tests can pin the capture moment.
        """
        self._clock = clock

    def create(self, ticker: IndexTicker, price: Decimal) -> PriceHistory:
        """Return a new observation with a captured UNIX-seconds timestamp."""
        return PriceHistory(
            ticker=ticker,
            price=price,
            timestamp=int(self._clock()),
        )
