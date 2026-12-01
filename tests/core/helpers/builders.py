"""Builders for core composition-root tests."""

from app.core.container import Container
from app.core.settings import Settings


def build_container() -> Container:
    """Build a container isolated from the developer's local `.env` file.

    Returns:
        Container backed by an empty database credential; lifecycle tests never
        open a database connection, so no real credential is needed.
    """
    return Container(Settings(DB_PASSWORD=""))
