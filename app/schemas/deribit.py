"""Optional schemas for validating Deribit API payloads in upper layers."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IndexPriceResult(BaseModel):
    """Result payload of Deribit's index price method."""

    model_config = ConfigDict(extra="ignore")

    index_price: Decimal = Field(gt=0)


class DeribitRPCError(BaseModel):
    """JSON-RPC error object returned by Deribit."""

    code: int
    message: str
    data: dict[str, object] | None = None


class DeribitRPCResponse(BaseModel):
    """JSON-RPC envelope returned by Deribit."""

    model_config = ConfigDict(extra="ignore")

    jsonrpc: Literal["2.0"]
    id: int | str | None = None
    result: IndexPriceResult | None = None
    error: DeribitRPCError | None = None
