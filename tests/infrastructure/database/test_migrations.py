"""Smoke tests for the migrated PostgreSQL schema."""

import asyncio

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.settings import Settings
from app.infrastructure.database.engine.factory import PersistenceFactory
from tests.infrastructure.database.fixtures.database import ALEMBIC_INI_PATH


async def test_alembic_schema_is_at_head(db_session: AsyncSession) -> None:
    """The isolated test database has exactly the current migration head recorded."""
    alembic_config = Config(str(ALEMBIC_INI_PATH))
    heads = ScriptDirectory.from_config(alembic_config).get_heads()

    result = await db_session.exec(text("SELECT version_num FROM alembic_version"))

    assert set(result.scalars().all()) == set(heads)


async def test_alembic_schema_has_no_model_drift(
    migrated_test_settings: Settings,
) -> None:
    """SQLModel metadata and the migrated test schema do not diverge."""
    alembic_config = Config(str(ALEMBIC_INI_PATH))
    database_url = PersistenceFactory(migrated_test_settings).database_url.render_as_string(hide_password=False)
    alembic_config.set_main_option("sqlalchemy.url", database_url)

    await asyncio.to_thread(command.check, alembic_config)
