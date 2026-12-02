"""Tests for runtime settings validation."""

import math

import pytest
from pydantic import ValidationError

from app.core.settings import Settings


def test_deribit_base_url_must_have_trailing_slash_for_aiohttp() -> None:
    """A base URL without trailing slash is rejected before session creation."""
    with pytest.raises(ValidationError):
        Settings(
            DB_PASSWORD="",
            DERIBIT_BASE_URL="https://test.deribit.com/api/v2",
        )


@pytest.mark.parametrize("field_name", ["CELERY_BROKER_URL", "CELERY_RESULT_BACKEND"])
def test_celery_urls_must_be_redis_urls(field_name: str) -> None:
    """Celery broker/backend settings reject non-Redis URL schemes."""
    with pytest.raises(ValidationError):
        Settings(
            DB_PASSWORD="",
            **{field_name: "https://localhost:6379/0"},
        )


def test_redis_url_pattern_accepts_auth_tls_port_and_database() -> None:
    """The Redis pattern accepts the standard authenticated rediss URL form."""
    settings = Settings(
        DB_PASSWORD="",
        CELERY_BROKER_URL="rediss://:password@example.com:6380/0",
    )

    assert settings.CELERY_BROKER_URL == "rediss://:password@example.com:6380/0"


def test_empty_env_values_fall_back_to_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    """An empty template value is ignored so defaults stay in effect."""
    monkeypatch.setenv("DB_PASSWORD", "secret")
    monkeypatch.setenv("DB_PORT", "")
    monkeypatch.setenv("DERIBIT_TIMEOUT_SECONDS", "")

    settings = Settings(_env_file=None)

    assert settings.DB_PORT == 5432
    assert math.isclose(settings.DERIBIT_TIMEOUT_SECONDS, 10.0)


def test_empty_required_password_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    """The mandatory password cannot be satisfied by an empty value."""
    monkeypatch.setenv("DB_PASSWORD", "")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
