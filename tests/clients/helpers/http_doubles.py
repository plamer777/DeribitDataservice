"""HTTP transport doubles for deterministic Deribit failure tests."""

from collections.abc import Mapping
from types import TracebackType
from typing import Self, cast
from unittest.mock import Mock

import aiohttp


class StubbedResponse:
    """Implement the small async response surface consumed by DeribitClient."""

    def __init__(
        self,
        *,
        body: bytes = b"{}",
        status: int = 200,
        headers: Mapping[str, str] | None = None,
        enter_error: Exception | None = None,
    ) -> None:
        """Store the scripted response or transport failure."""
        self.status = status
        self.headers = headers or {}
        self._body = body
        self._enter_error = enter_error

    async def __aenter__(self) -> Self:
        """Enter the request context or reproduce a transport failure."""
        if self._enter_error is not None:
            raise self._enter_error
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Release the scripted response without additional behavior."""

    async def read(self) -> bytes:
        """Return the scripted response bytes."""
        return self._body


def mock_session_for_response(response: StubbedResponse) -> aiohttp.ClientSession:
    """Build a ClientSession mock whose next GET returns the scripted response."""
    session_mock = Mock(spec=aiohttp.ClientSession)
    session_mock.closed = False
    session_mock.get.return_value = response
    return cast(aiohttp.ClientSession, session_mock)
