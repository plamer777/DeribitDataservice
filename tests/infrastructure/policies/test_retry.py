"""Tests for retry delay resolution."""

import asyncio

import pytest

from app.infrastructure.deribit.exceptions import DeribitUnavailableError
from app.infrastructure.policies.retry import RetryPolicy


async def test_run_uses_fixed_retry_delay_instead_of_backoff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Even a zero caller-provided delay fully replaces exponential backoff."""
    sleeps: list[float] = []

    real_sleep = asyncio.sleep

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        await real_sleep(0)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    policy = RetryPolicy(
        attempts=2,
        backoff=10.0,
        retryable_exceptions=(DeribitUnavailableError,),
    )
    attempts = 0

    def operation() -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise DeribitUnavailableError(retry_after=7.5)
        return "ok"

    result = await policy.run(operation, retry_delay=0.0)

    assert result == "ok"
    assert sleeps == [0.0]


async def test_run_uses_exception_specific_retry_delay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A delay callback can use transport metadata carried by the exception."""
    sleeps: list[float] = []

    real_sleep = asyncio.sleep

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        await real_sleep(0)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    policy = RetryPolicy(
        attempts=2,
        backoff=10.0,
        retryable_exceptions=(DeribitUnavailableError,),
    )
    attempts = 0

    def operation() -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise DeribitUnavailableError(retry_after=7.5)
        return "ok"

    def resolve_delay(exc: Exception) -> float | None:
        if isinstance(exc, DeribitUnavailableError):
            return exc.retry_after
        return None

    result = await policy.run(operation, retry_delay=resolve_delay)

    assert result == "ok"
    assert sleeps == [7.5]


async def test_run_falls_back_to_backoff_when_delay_callback_returns_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Absence of a server hint preserves the default exponential delay."""
    sleeps: list[float] = []

    real_sleep = asyncio.sleep

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        await real_sleep(0)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    policy = RetryPolicy(
        attempts=2,
        backoff=0.5,
        retryable_exceptions=(DeribitUnavailableError,),
    )
    attempts = 0

    def operation() -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise DeribitUnavailableError()
        return "ok"

    result = await policy.run(operation, retry_delay=lambda _exc: None)

    assert result == "ok"
    assert sleeps == [0.5]


async def test_run_uses_default_backoff_without_delay_override() -> None:
    """A missing server hint uses exponential backoff for retryable failures."""
    policy = RetryPolicy(
        attempts=2,
        backoff=0,
        retryable_exceptions=(DeribitUnavailableError,),
    )
    attempts = 0

    def operation() -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise DeribitUnavailableError()
        return "ok"

    assert await policy.run(operation) == "ok"


async def test_run_rejects_zero_attempt_budget() -> None:
    """A policy without even a first attempt cannot execute an operation."""
    policy = RetryPolicy(
        attempts=0,
        backoff=0,
        retryable_exceptions=(DeribitUnavailableError,),
    )

    with pytest.raises(AssertionError):
        await policy.run(lambda: "unreachable")


async def test_run_reraises_retryable_error_after_final_attempt() -> None:
    """The attempt budget is finite and the last transient error escapes."""
    policy = RetryPolicy(
        attempts=1,
        backoff=0,
        retryable_exceptions=(DeribitUnavailableError,),
    )

    def operation() -> str:
        raise DeribitUnavailableError()

    with pytest.raises(DeribitUnavailableError):
        await policy.run(operation)


async def test_run_awaits_async_operation_result() -> None:
    """The policy supports coroutine-returning operations as well as sync ones."""
    policy = RetryPolicy(
        attempts=1,
        backoff=0,
        retryable_exceptions=(DeribitUnavailableError,),
    )

    async def operation() -> str:
        await asyncio.sleep(0)
        return "async-ok"

    assert await policy.run(operation) == "async-ok"
