"""Deterministic tests for Deribit response classification and transport failures.

Live contract tests still call the real testnet API. HTTP boundary doubles are
used only here for failure branches that the public testnet cannot produce
deterministically.
"""

from datetime import UTC, datetime
from email.utils import format_datetime

import aiohttp
import pytest

from app.domain.ticker import IndexTicker
from app.infrastructure.deribit.client import DeribitClient
from app.infrastructure.deribit.exceptions import (
    DeribitError,
    DeribitRequestError,
    DeribitResponseError,
    DeribitUnavailableError,
)
from tests.clients.helpers.http_doubles import StubbedResponse, mock_session_for_response


async def test_transport_error_is_translated_to_unavailable() -> None:
    """Network-level aiohttp failures become transient Deribit errors."""
    response = StubbedResponse(enter_error=aiohttp.ClientConnectionError("connection failed"))
    client = DeribitClient(mock_session_for_response(response))

    with pytest.raises(DeribitUnavailableError, match="transport error"):
        await client.get_index_price(IndexTicker.BTC_USD)


async def test_invalid_json_body_is_translated_to_response_error() -> None:
    """Malformed response bytes are rejected before payload interpretation."""
    client = DeribitClient(mock_session_for_response(StubbedResponse(body=b"not-json")))

    with pytest.raises(DeribitResponseError, match="invalid JSON"):
        await client.get_index_price(IndexTicker.BTC_USD)


async def test_non_object_json_body_is_translated_to_response_error() -> None:
    """A valid non-object JSON value does not satisfy the API payload boundary."""
    client = DeribitClient(mock_session_for_response(StubbedResponse(body=b"[]")))

    with pytest.raises(DeribitResponseError, match="not an object"):
        await client.get_index_price(IndexTicker.BTC_USD)


def test_error_message_includes_machine_detail() -> None:
    """Transport classification errors keep concise diagnostic details."""
    error = DeribitError(detail="HTTP error: 503")

    assert str(error) == "Deribit integration failed: HTTP error: 503"


def test_check_http_status_accepts_success_status() -> None:
    """2xx statuses do not raise transport errors."""
    assert DeribitClient._check_http_status(200, {}) is None


@pytest.mark.parametrize("status", [429, 500, 503])
def test_check_http_status_maps_retryable_statuses_to_unavailable(status: int) -> None:
    """Rate limiting and server-side statuses are transient failures."""
    with pytest.raises(DeribitUnavailableError):
        DeribitClient._check_http_status(status, {})


def test_check_http_status_maps_other_failures_to_request_error() -> None:
    """Ordinary 4xx statuses are permanent request failures."""
    with pytest.raises(DeribitRequestError):
        DeribitClient._check_http_status(400, {})


def test_get_retry_after_returns_none_without_header() -> None:
    """Absence of a server hint falls back to local backoff."""
    assert DeribitClient._get_retry_after({}) is None


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("2.5", 2.5),
        ("-3", 0.0),
    ],
)
def test_get_retry_after_parses_numeric_seconds(header: str, expected: float) -> None:
    """Numeric Retry-After values are clamped to a non-negative delay."""
    assert DeribitClient._get_retry_after({"Retry-After": header}) == expected


def test_get_retry_after_parses_http_date() -> None:
    """HTTP-date Retry-After values become a relative positive delay."""
    retry_at = datetime(2098, 1, 1, tzinfo=UTC)

    delay = DeribitClient._get_retry_after({"Retry-After": format_datetime(retry_at)})

    assert delay is not None
    assert delay > 0


def test_get_retry_after_treats_naive_http_date_as_utc() -> None:
    """A date without an explicit timezone is interpreted as UTC."""
    delay = DeribitClient._get_retry_after({"Retry-After": "Wed, 01 Jan 2098 00:00:00"})

    assert delay is not None
    assert delay > 0


def test_get_retry_after_returns_none_for_invalid_value() -> None:
    """Malformed Retry-After values are ignored instead of breaking classification."""
    assert DeribitClient._get_retry_after({"Retry-After": "not-a-date"}) is None


def test_server_retry_delay_uses_transient_error_hint() -> None:
    """The retry policy receives the server hint carried by transient errors."""
    assert DeribitClient._server_retry_delay(DeribitUnavailableError(retry_after=1.25)) == pytest.approx(1.25)


def test_server_retry_delay_ignores_other_exceptions() -> None:
    """Only Deribit transient errors carry transport retry metadata."""
    assert DeribitClient._server_retry_delay(ValueError("boom")) is None
