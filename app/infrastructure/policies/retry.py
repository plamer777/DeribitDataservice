"""Bounded retry for transient failures, with logging and backoff."""

import asyncio
import inspect
import logging
from collections.abc import Awaitable, Callable

from sqlalchemy.exc import InterfaceError, OperationalError

from app.core.settings import DB_RETRY_ATTEMPTS, DB_RETRY_BACKOFF_SECONDS

logger = logging.getLogger(__name__)


class RetryPolicy:
    """Retry a transient-failing operation with exponential backoff."""

    def __init__(
        self,
        attempts: int = DB_RETRY_ATTEMPTS,
        backoff: float = DB_RETRY_BACKOFF_SECONDS,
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

    async def run[T](self, operation: Callable[[], T | Awaitable[T]]) -> T:
        """Execute `operation`, retrying configured transient failures.

        Args:
            operation: Sync or async callable to run; each retry re-invokes
                it, so it must be safe to repeat.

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

                delay = self._backoff * 2 ** (attempt - 1)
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
