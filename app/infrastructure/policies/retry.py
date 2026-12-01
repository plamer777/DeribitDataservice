"""Bounded retry for transient failures, with logging and backoff."""

import asyncio
import inspect
import logging
from collections.abc import Awaitable, Callable

from sqlalchemy.exc import InterfaceError, OperationalError

RetryDelayOverride = float | Callable[[Exception], float | None]

logger = logging.getLogger(__name__)


class RetryPolicy:
    """Retry a transient-failing operation with exponential backoff."""

    def __init__(
        self,
        attempts: int,
        backoff: float,
        retryable_exceptions: tuple[type[Exception], ...] = (
            OperationalError,
            InterfaceError,
        ),
    ) -> None:
        """Configure the attempt budget and backoff seed.

        Args:
            attempts: Total tries allowed, including the first.
            backoff: Base delay in seconds; doubles each retry.
            retryable_exceptions: Tuple of exception types to retry on.
        """
        self._attempts = attempts
        self._backoff = backoff
        self._retryable_exceptions = retryable_exceptions

    async def run[T](
        self,
        operation: Callable[[], T | Awaitable[T]],
        retry_delay: RetryDelayOverride | None = None,
    ) -> T:
        """Execute `operation`, retrying configured transient failures.

        Args:
            operation: Sync or async callable to run; each retry re-invokes
                it, so it must be safe to repeat.
            retry_delay: Fixed delay in seconds, or a callback receiving the
                caught exception. A callback may return `None` to fall back to
                exponential backoff for that attempt.

        Returns:
            The operation's result on first success.

        Raises:
            Exception: The last transient error once `attempts` run out,
                or a permanent error immediately.
        """
        for attempt in range(1, self._attempts + 1):
            try:
                return await self._invoke(operation)
            except self._retryable_exceptions as exc:
                if attempt == self._attempts:
                    raise

                default_delay = self._backoff * 2 ** (attempt - 1)
                override_delay = self._resolve_retry_delay(retry_delay, exc)
                delay = default_delay if override_delay is None else max(0.0, override_delay)
                logger.warning(
                    "transient failure (attempt %d/%d), retrying in %.2fs: %s",
                    attempt,
                    self._attempts,
                    delay,
                    exc,
                )
                await asyncio.sleep(delay)

        raise AssertionError

    @staticmethod
    def _resolve_retry_delay(
        retry_delay: RetryDelayOverride | None,
        exc: Exception,
    ) -> float | None:
        """Resolve an optional caller-provided retry delay.

        Args:
            retry_delay: Fixed delay or per-exception callback.
            exc: Transient exception caught by the retry loop.

        Returns:
            Delay in seconds, or none when exponential backoff should be used.
        """
        if retry_delay is None:
            return None

        if isinstance(retry_delay, (int, float)):
            return float(retry_delay)

        return retry_delay(exc)

    @staticmethod
    async def _invoke[T](operation: Callable[[], T | Awaitable[T]]) -> T:
        """Call the operation and await it when it returns a coroutine.

        Args:
            operation: Sync or async callable.

        Returns:
            The operation's result.
        """
        result = operation()
        if inspect.isawaitable(result):
            return await result
        return result
