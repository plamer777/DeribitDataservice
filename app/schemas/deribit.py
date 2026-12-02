"""Optional schemas for validating Deribit API payloads in upper layers."""

from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.infrastructure.deribit.exceptions import InvalidDeribitRPCOutcomeError


class IndexPriceResult(BaseModel):
    """Result payload of Deribit's index price method."""

    model_config = ConfigDict(extra="ignore")

    index_price: Decimal = Field(gt=0, max_digits=28, decimal_places=12)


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

    @model_validator(mode="after")
    def reject_conflicting_outcome(self) -> Self:
        """Reject envelopes that contain both success and error outcomes."""
        if self.result is not None and self.error is not None:
            raise InvalidDeribitRPCOutcomeError
        return self
