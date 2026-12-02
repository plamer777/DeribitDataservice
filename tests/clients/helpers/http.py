"""Lifecycle helpers for live Deribit client tests."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.domain.ticker import IndexTicker
from app.infrastructure.deribit.client import DeribitClient
from app.infrastructure.deribit.exceptions import DeribitUnavailableError
from app.infrastructure.policies.retry import RetryPolicy
from tests.clients.helpers.builders import deribit_settings
from tests.clients.helpers.data import FALLBACK_BASE_URL


@asynccontextmanager
async def started_deribit_client(
    retry_policy: RetryPolicy | None = None,
) -> AsyncIterator[DeribitClient]:
    """Yield a started client and close its aiohttp session after the test.

    Args:
        retry_policy: Optional retry policy to wire into the client.

    Yields:
        Started Deribit client pointed at the public testnet API.
    """
    client = DeribitClient.from_settings(
        deribit_settings(),
        retry_policy=retry_policy,
    )
    try:
        yield client
    finally:
        await client.close()


class FallbackDeribitClient:
    """Try testnet first, then the main public endpoint on transient failure."""

    def __init__(self, primary: DeribitClient, fallback: DeribitClient) -> None:
        """Store both real clients."""
        self._primary = primary
        self._fallback = fallback

    async def get_index_price(self, ticker: IndexTicker) -> dict[str, object]:
        """Return a payload from testnet or fall back to mainnet on 5xx/timeout."""
        try:
            return await self._primary.get_index_price(ticker)
        except DeribitUnavailableError:
            return await self._fallback.get_index_price(ticker)


@asynccontextmanager
async def started_live_deribit_client(
    retry_policy: RetryPolicy | None = None,
) -> AsyncIterator[FallbackDeribitClient]:
    """Yield testnet client with a mainnet fallback and close both sessions."""
    policy = retry_policy or RetryPolicy(
        attempts=3,
        backoff=1.0,
        retryable_exceptions=(DeribitUnavailableError,),
    )
    primary = DeribitClient.from_settings(
        deribit_settings(),
        retry_policy=policy,
    )
    fallback = DeribitClient.from_settings(
        deribit_settings(FALLBACK_BASE_URL),
        retry_policy=policy,
    )
    try:
        yield FallbackDeribitClient(primary, fallback)
    finally:
        await primary.close()
        await fallback.close()
