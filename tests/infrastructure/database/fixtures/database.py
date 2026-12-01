"""PostgreSQL fixtures for database integration tests."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from sqlalchemy import delete
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.settings import Settings, get_settings
from app.infrastructure.database.engine.factory import PersistenceFactory
from app.infrastructure.database.models.price_history import PriceHistory
from app.infrastructure.database.repositories.price_repo import PriceRepository

TEST_DATABASE_NAME = "deribit_test"
ALEMBIC_INI_PATH = Path(__file__).parents[4] / "alembic.ini"

SeedPriceHistory = Callable[[Sequence[PriceHistory]], Awaitable[None]]


async def ensure_test_database(settings: Settings) -> None:
    """Create the isolated test database when it does not exist yet."""
    connection = await asyncpg.connect(
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        database="postgres",
    )
    try:
        exists = await connection.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1",
            TEST_DATABASE_NAME,
        )
        if not exists:
            await connection.execute(f'CREATE DATABASE "{TEST_DATABASE_NAME}"')
    finally:
        await connection.close()


async def clear_price_history(persistence_factory: PersistenceFactory) -> None:
    """Delete all test rows in a committed transaction."""
    async with persistence_factory.engine.begin() as connection:
        await connection.execute(delete(PriceHistory))


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def migrated_test_settings() -> Settings:
    """Create and migrate the isolated PostgreSQL test database."""
    settings = get_settings().model_copy(update={"DB_NAME": TEST_DATABASE_NAME})
    await ensure_test_database(settings)

    database_url = PersistenceFactory(settings).database_url.render_as_string(hide_password=False)
    alembic_config = Config(str(ALEMBIC_INI_PATH))
    alembic_config.set_main_option("sqlalchemy.url", database_url)
    await asyncio.to_thread(command.upgrade, alembic_config, "head")

    return settings


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def persistence_factory(migrated_test_settings: Settings) -> AsyncIterator[PersistenceFactory]:
    """Provide one session-scoped persistence factory for integration tests."""
    factory = PersistenceFactory(migrated_test_settings)
    yield factory
    await factory.close()


@pytest_asyncio.fixture(autouse=True, loop_scope="session")
async def clean_price_history(persistence_factory: PersistenceFactory) -> AsyncIterator[None]:
    """Isolate each test from both leftover and newly committed rows."""
    await clear_price_history(persistence_factory)
    yield
    await clear_price_history(persistence_factory)


@pytest_asyncio.fixture(loop_scope="session")
async def db_session(
    persistence_factory: PersistenceFactory,
) -> AsyncIterator[AsyncSession]:
    """Provide a session whose unfinished transaction is rolled back after the test."""
    async with persistence_factory.sessions() as session:
        yield session
        await session.rollback()


@pytest.fixture
def seed_price_history(persistence_factory: PersistenceFactory) -> SeedPriceHistory:
    """Commit seed records in an independent session before test assertions."""

    async def seed(records: Sequence[PriceHistory]) -> None:
        async with persistence_factory.get_session() as session:
            session.add_all(records)
            await session.commit()

    return seed


@pytest.fixture
def price_repository() -> PriceRepository:
    """Return the repository under test."""
    return PriceRepository(PriceHistory)
