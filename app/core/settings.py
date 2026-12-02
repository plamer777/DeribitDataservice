"""Application settings and constants loaded from the environment."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

HTTP_URL_WITH_TRAILING_SLASH_PATTERN = r"^https?://[^\s/?#]+[^\s?#]*/$"
REDIS_URL_PATTERN = r"^rediss?://(?:[^\s/@]+@)?[^\s/@:]+(?::\d+)?(?:/\d+)?/?$"


class Settings(BaseSettings):
    """Typed view over `.env` and process environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_USER: str = "postgres"
    DB_PASSWORD: str
    DB_NAME: str = "deribit"
    DB_POOL_PRE_PING: bool = True

    DERIBIT_BASE_URL: str = Field(
        default="https://test.deribit.com/api/v2/",
        pattern=HTTP_URL_WITH_TRAILING_SLASH_PATTERN,
    )
    DERIBIT_TIMEOUT_SECONDS: float = Field(default=10.0, gt=0)
    DERIBIT_CONNECT_TIMEOUT_SECONDS: float = Field(default=5.0, gt=0)
    DERIBIT_SOCK_READ_TIMEOUT_SECONDS: float = Field(default=10.0, gt=0)
    DERIBIT_RETRY_ATTEMPTS: int = Field(default=3, ge=1)
    DERIBIT_RETRY_BACKOFF_SECONDS: float = Field(default=0.5, ge=0)

    CELERY_BROKER_URL: str = Field(
        default="redis://localhost:6379/0",
        pattern=REDIS_URL_PATTERN,
    )
    CELERY_RESULT_BACKEND: str = Field(
        default="redis://localhost:6379/0",
        pattern=REDIS_URL_PATTERN,
    )

    COLLECTION_INTERVAL_SECONDS: float = Field(default=60.0, gt=0)

    TELEGRAM_BOT_TOKEN: SecretStr | None = None
    TELEGRAM_HISTORY_PAGE_SIZE: int = Field(default=5, ge=1, le=10)
    TELEGRAM_POLLING_TIMEOUT_SECONDS: int = Field(default=30, ge=1)
    TELEGRAM_STARTUP_ATTEMPTS: int = Field(default=3, ge=1)
    TELEGRAM_STARTUP_RETRY_DELAY_SECONDS: float = Field(default=5.0, ge=0)

    LOG_LEVEL: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Return the shared settings instance."""
    return Settings()


APP_NAME: str = "Deribit Market Data Collector"
APP_VERSION: str = "0.1.0"




DERIBIT_RETRYABLE_RPC_CODES = {
    10028,  # too_many_requests
    10040,  # retry
    10066,  # too_many_concurrent_requests
    11051,  # system_maintenance
    11094,  # internal_server_error
    13028,  # temporarily_unavailable
}

DERIBIT_RETRYABLE_HTTP_STATUSES = {
    429,
    500,
    502,
    503,
    504,
}
