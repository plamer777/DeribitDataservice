"""Live tests for the Deribit public index price client."""

from decimal import Decimal

import pytest

from app.infrastructure.deribit.exceptions import DeribitUnavailableError
from app.infrastructure.deribit.schemas import IndexTicker
from app.infrastructure.policies.retry import RetryPolicy
from tests.clients.helpers.http import started_deribit_client

pytestmark = pytest.mark.live


@pytest.mark.parametrize("ticker", [IndexTicker.BTC_USD, IndexTicker.ETH_USD])
async def test_get_index_price_returns_raw_api_payload(ticker: IndexTicker) -> None:
    """The client returns the complete decoded API payload without schema filtering."""
    async with started_deribit_client() as client:
        payload = await client.get_index_price(ticker)

    assert payload["jsonrpc"] == "2.0"
    assert "error" not in payload
    assert isinstance(payload["result"], dict)
    assert isinstance(payload["result"]["index_price"], Decimal)
    assert payload["result"]["index_price"] > 0
    assert isinstance(payload["result"]["estimated_delivery_price"], Decimal)


async def test_get_index_price_accepts_explicit_retry_policy() -> None:
    """An explicitly supplied retry policy remains compatible with the client."""
    retry_policy = RetryPolicy(
        attempts=1,
        backoff=0,
        retryable_exceptions=(DeribitUnavailableError,),
    )

    async with started_deribit_client(retry_policy=retry_policy) as client:
        payload = await client.get_index_price(IndexTicker.BTC_USD)

    assert payload["jsonrpc"] == "2.0"
    assert isinstance(payload["result"]["index_price"], Decimal)
