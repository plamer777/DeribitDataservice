"""Async HTTP client for Deribit public market data."""

import json
import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from email.utils import parsedate_to_datetime
from typing import Any, Self

import aiohttp

from app.application.contracts.deribit import AbstractDeribitClient
from app.core.settings import DERIBIT_RETRYABLE_HTTP_STATUSES
from app.domain.ticker import IndexTicker
from app.infrastructure.deribit.client_settings import DeribitClientSettings
from app.infrastructure.deribit.exceptions import (
    DeribitClientStateError,
    DeribitRequestError,
    DeribitResponseError,
    DeribitUnavailableError,
)
from app.infrastructure.policies.retry import RetryPolicy

logger = logging.getLogger(__name__)


class DeribitClient(AbstractDeribitClient):
    """Fetch public Deribit API payloads without applying response schemas."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        retry_policy: RetryPolicy | None = None,
    ) -> None:
        """Store client configuration without opening loop-bound resources.

        Args:
            session: Open aiohttp client session.
            retry_policy: Policy for transient failures. When omitted, every request
                is executed exactly once.
        """
        self._session: aiohttp.ClientSession | None = session
        self._retry_policy = retry_policy

    @classmethod
    def from_settings(
        cls,
        settings: DeribitClientSettings,
        retry_policy: RetryPolicy | None = None,
    ) -> Self:
        """Create a configured client that owns its aiohttp session.

        Args:
            settings: Application settings carrying the Deribit base URL and timeouts.
            retry_policy: Optional retry policy for transient failures.

        Returns:
            Configured client with an open aiohttp session.
        """
        timeout = aiohttp.ClientTimeout(
            total=settings.DERIBIT_TIMEOUT_SECONDS,
            connect=settings.DERIBIT_CONNECT_TIMEOUT_SECONDS,
            sock_read=settings.DERIBIT_SOCK_READ_TIMEOUT_SECONDS,
        )
        session = aiohttp.ClientSession(
            base_url=settings.DERIBIT_BASE_URL,
            timeout=timeout,
        )
        return cls(session, retry_policy=retry_policy)

    @property
    def is_started(self) -> bool:
        """Return whether the owned HTTP session is open."""
        return self._session is not None and not self._session.closed

    async def close(self) -> None:
        """Close the owned aiohttp session and release connectors."""
        if self._session is None:
            return

        await self._session.close()
        self._session = None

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
            retry_delay=self._server_retry_delay,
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
        session = self._require_session()

        try:
            async with session.get(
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

    def _require_session(self) -> aiohttp.ClientSession:
        """Return the open session or reject use outside the managed lifecycle.

        Returns:
            Open aiohttp session owned by this client.

        Raises:
            DeribitClientStateError: The client was not started or was closed.
        """
        if self._session is None or self._session.closed:
            raise DeribitClientStateError()
        return self._session

    @staticmethod
    def _server_retry_delay(exc: Exception) -> float | None:
        """Expose a server-provided retry hint to the generic retry policy.

        Args:
            exc: Transient exception caught by the retry policy.

        Returns:
            `Retry-After` delay in seconds, or none to use exponential backoff.
        """
        if isinstance(exc, DeribitUnavailableError):
            return exc.retry_after
        return None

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
