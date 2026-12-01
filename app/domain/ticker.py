"""Domain ticker values supported by the market data service."""

from enum import StrEnum


class IndexTicker(StrEnum):
    """Supported Deribit index tickers."""

    BTC_USD = "btc_usd"
    ETH_USD = "eth_usd"
