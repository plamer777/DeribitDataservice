
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IndexTicker(StrEnum):
    """Enum for Deribit index tickers."""

    BTC_USD = "btc_usd"
    ETH_USD = "eth_usd"


class IndexPriceResult(BaseModel):
    """Model for Deribit index price result."""

    model_config = ConfigDict(extra="ignore")

    index_price: Decimal = Field(gt=0)


class DeribitRPCError(BaseModel):
    """Model for Deribit RPC error."""

    code: int
    message: str
    data: dict[str, object] | None = None


class DeribitRPCResponse(BaseModel):
    """Model for Deribit RPC response."""

    model_config = ConfigDict(extra="ignore")

    jsonrpc: Literal["2.0"]
    id: int | str | None = None
    result: IndexPriceResult | None = None
    error: DeribitRPCError | None = None
