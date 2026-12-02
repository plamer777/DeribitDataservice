"""Response schemas for stored price observations."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.domain.ticker import IndexTicker


class PriceRecordResponse(BaseModel):
    """One stored price observation ready for an API response."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    ticker: IndexTicker
    price: Decimal
    timestamp: int
