"""Async HTTP client for Deribit public market data."""

import json
import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from email.utils import parsedate_to_datetime
from typing import Any

import aiohttp

from app.core.settings import DERIBIT_RETRYABLE_HTTP_STATUSES
from app.infrastructure.deribit.exceptions import (
    DeribitRequestError,
    DeribitResponseError,
    DeribitUnavailableError,
)
from app.infrastructure.deribit.schemas import IndexTicker
from app.infrastructure.policies.retry import RetryPolicy

logger = logging.getLogger(__name__)


class DeribitClient:
    """Fetch public Deribit API payloads without applying response schemas."""

    def __init__(
        self,
        http_client: aiohttp.ClientSession,
        retry_policy: RetryPolicy | None = None,
    ) -> None:
        """Store the HTTP transport and optional retry policy.

        Args:
            http_client: Long-lived async session configured with the Deribit base URL.
            retry_policy: Policy for transient failures. When omitted, every request
                is executed exactly once.
        """
        self._http = http_client
        self._retry_policy = retry_policy

    async def get_index_price(self, ticker: IndexTicker) -> dict[str, Any]:
        """Fetch the raw decoded payload of Deribit's ``get_index_price`` method.

        Args:
            ticker: Supported index ticker.

        Returns:
            The decoded JSON object exactly as the API transport returned it,
            except that JSON floating-point numbers are represented as decimals.
        """
        if self._retry_policy is None:
            return await self._fetch_index_price(ticker)

        return await self._retry_policy.run(
            operation=lambda: self._fetch_index_price(ticker),
        )

    async def _fetch_index_price(self, ticker: IndexTicker) -> dict[str, Any]:
        """Fetch and decode one index price response.

        Args:
            ticker: Supported index ticker.

        Returns:
            Decoded JSON object returned by Deribit.

        Raises:
            DeribitUnavailableError: The transport or service failed transiently.
            DeribitRequestError: The request was rejected permanently.
            DeribitResponseError: The response body is not a JSON object.
        """
        try:
            async with self._http.get(
                "public/get_index_price",
                params={"index_name": ticker.value},
            ) as response:
                self._check_http_status(response.status, response.headers)
                body = await response.read()
        except (TimeoutError, aiohttp.ClientError) as exc:
            raise DeribitUnavailableError(
                detail=f"transport error: {type(exc).__name__}",
            ) from exc

        try:
            data: Any = json.loads(body, parse_float=Decimal)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise DeribitResponseError(detail="invalid JSON") from exc

        if not isinstance(data, dict):
            raise DeribitResponseError(detail="top-level JSON value is not an object")

        return data

    @staticmethod
    def _check_http_status(status: int, headers: Mapping[str, str]) -> None:
        """Translate HTTP status failures into client exceptions.

        Args:
            status: HTTP status code.
            headers: HTTP response headers.

        Raises:
            DeribitUnavailableError: The status represents a transient failure.
            DeribitRequestError: The status represents a permanent failure.
        """
        if 200 <= status < 300:
            return

        if status in DERIBIT_RETRYABLE_HTTP_STATUSES or status >= 500:
            raise DeribitUnavailableError(
                detail=f"HTTP error: {status}",
                retry_after=DeribitClient._get_retry_after(headers),
            )

        raise DeribitRequestError(detail=f"HTTP error: {status}")

    @staticmethod
    def _get_retry_after(headers: Mapping[str, str]) -> float | None:
        """Parse Retry-After as seconds or an HTTP date.

        Args:
            headers: HTTP response headers.

        Returns:
            Delay in seconds, or none when the header is absent or invalid.
        """
        value = headers.get("Retry-After")
        if value is None:
            return None

        try:
            return max(0.0, float(value))
        except ValueError:
            try:
                retry_at = parsedate_to_datetime(value)
                if retry_at.tzinfo is None:
                    retry_at = retry_at.replace(tzinfo=UTC)

                return max(
                    0.0,
                    (retry_at - datetime.now(UTC)).total_seconds(),
                )
            except (TypeError, ValueError, OverflowError):
                logger.warning("Invalid Retry-After header: %s", value)
                return None
