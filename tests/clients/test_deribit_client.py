"""Live tests for the Deribit public index price client."""

from decimal import Decimal

import aiohttp
import pytest

from app.infrastructure.deribit.client import DeribitClient
from app.infrastructure.deribit.exceptions import DeribitUnavailableError
from app.infrastructure.deribit.schemas import IndexTicker
from app.infrastructure.policies.retry import RetryPolicy
from tests.clients.helpers.data import BASE_URL, TESTNET_TIMEOUT_SECONDS

pytestmark = pytest.mark.live


@pytest.mark.parametrize("ticker", [IndexTicker.BTC_USD, IndexTicker.ETH_USD])
async def test_get_index_price_returns_raw_api_payload(ticker: IndexTicker) -> None:
    """The client returns the complete decoded API payload without schema filtering."""
    timeout = aiohttp.ClientTimeout(total=TESTNET_TIMEOUT_SECONDS)

    async with aiohttp.ClientSession(base_url=BASE_URL, timeout=timeout) as http_client:
        client = DeribitClient(http_client)
        payload = await client.get_index_price(ticker)

    assert payload["jsonrpc"] == "2.0"
    assert "error" not in payload
    assert isinstance(payload["result"], dict)
    assert isinstance(payload["result"]["index_price"], Decimal)
    assert payload["result"]["index_price"] > 0
    assert isinstance(payload["result"]["estimated_delivery_price"], Decimal)


async def test_get_index_price_accepts_explicit_retry_policy() -> None:
    """An explicitly supplied retry policy remains compatible with the client."""
    timeout = aiohttp.ClientTimeout(total=TESTNET_TIMEOUT_SECONDS)
    retry_policy = RetryPolicy(
        attempts=1,
        backoff=0,
        retryable_exceptions=(DeribitUnavailableError,),
    )

    async with aiohttp.ClientSession(base_url=BASE_URL, timeout=timeout) as http_client:
        client = DeribitClient(http_client, retry_policy=retry_policy)
        payload = await client.get_index_price(IndexTicker.BTC_USD)

    assert payload["jsonrpc"] == "2.0"
    assert isinstance(payload["result"]["index_price"], Decimal)
