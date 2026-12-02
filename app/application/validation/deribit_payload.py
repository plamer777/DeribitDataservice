"""Validation of raw Deribit payloads on the application boundary."""

from decimal import Decimal
from typing import Any

from pydantic import ValidationError

from app.core.settings import DERIBIT_RETRYABLE_RPC_CODES
from app.infrastructure.deribit.exceptions import (
    DeribitRequestError,
    DeribitResponseError,
    DeribitUnavailableError,
)
from app.schemas.deribit import DeribitRPCResponse


class IndexPriceValidator:
    """Validate a JSON-RPC envelope and extract its positive index price."""

    def extract_price(self, payload: dict[str, Any]) -> Decimal:
        """Return the index price or raise a classified Deribit boundary error.

        Raises:
            DeribitResponseError: The payload does not match the JSON-RPC contract
                or does not contain a result.
            DeribitUnavailableError: Deribit reported a retryable JSON-RPC error.
            DeribitRequestError: Deribit reported a permanent JSON-RPC error.
        """
        try:
            response = DeribitRPCResponse.model_validate(payload)
        except ValidationError as exc:
            raise DeribitResponseError(detail="payload does not match the JSON-RPC contract") from exc

        if response.error is not None:
            detail = f"JSON-RPC error {response.error.code}: {response.error.message}"
            if response.error.code in DERIBIT_RETRYABLE_RPC_CODES:
                raise DeribitUnavailableError(detail=detail)
            raise DeribitRequestError(detail=detail)

        if response.result is None:
            raise DeribitResponseError(detail="payload does not contain a result")

        return response.result.index_price
