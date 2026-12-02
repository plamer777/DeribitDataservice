"""Domain ticker values supported by the market data service."""

from enum import StrEnum


class IndexTicker(StrEnum):
    """Supported Deribit index tickers."""

    BTC_USD = "btc_usd"
    ETH_USD = "eth_usd"

    @classmethod
    def _missing_(cls, value: object) -> IndexTicker | None:
        """Resolve names and values case-insensitively, ignoring surrounding whitespace."""
        if isinstance(value, str):
            normalized = value.strip().casefold()
            for member in cls:
                if member.name.casefold() == normalized or member.value.casefold() == normalized:
                    return member
        return None
