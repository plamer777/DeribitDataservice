"""Lifecycle tests for the owned aiohttp session of DeribitClient."""

import pytest

from app.domain.ticker import IndexTicker
from app.infrastructure.deribit.client import DeribitClient
from app.infrastructure.deribit.exceptions import DeribitClientStateError, DeribitUnavailableError
from app.infrastructure.policies.retry import RetryPolicy
from tests.clients.helpers.builders import deribit_settings


async def test_client_is_started_when_created_from_settings() -> None:
    """The settings factory returns a ready client with an open aiohttp session."""
    client = DeribitClient.from_settings(deribit_settings())

    try:
        assert client.is_started
    finally:
        await client.close()


async def test_client_rejects_requests_after_close() -> None:
    """A closed client cannot be reused outside the managed lifecycle."""
    client = DeribitClient.from_settings(deribit_settings())
    await client.close()
    await client.close()

    assert not client.is_started
    with pytest.raises(DeribitClientStateError):
        await client.get_index_price(IndexTicker.BTC_USD)



async def test_client_with_retry_policy_still_rejects_use_after_close() -> None:
    """Retry configuration does not hide lifecycle misuse before any HTTP call."""
    client = DeribitClient.from_settings(
        deribit_settings(),
        retry_policy=RetryPolicy(
            attempts=1,
            backoff=0,
            retryable_exceptions=(DeribitUnavailableError,),
        ),
    )
    await client.close()

    with pytest.raises(DeribitClientStateError):
        await client.get_index_price(IndexTicker.BTC_USD)
