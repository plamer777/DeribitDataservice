"""Builders for Deribit client test configuration."""

from app.core.settings import Settings
from tests.clients.helpers.data import BASE_URL, TESTNET_TIMEOUT_SECONDS


def deribit_settings(base_url: str = BASE_URL) -> Settings:
    """Build settings isolated from the developer's local `.env` file.

    Returns:
        Settings pointed at the public Deribit testnet with a dummy DB password.
    """
    return Settings(
        DB_PASSWORD="",
        DERIBIT_BASE_URL=base_url,
        DERIBIT_TIMEOUT_SECONDS=TESTNET_TIMEOUT_SECONDS,
    )
