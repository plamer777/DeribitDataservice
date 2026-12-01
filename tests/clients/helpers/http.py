"""Lifecycle helpers for live Deribit client tests."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.infrastructure.deribit.client import DeribitClient
from app.infrastructure.policies.retry import RetryPolicy
from tests.clients.helpers.builders import deribit_settings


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
