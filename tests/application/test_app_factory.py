"""Tests for FastAPI application assembly and lifespan wiring."""

from app.application.app_factory import AppFactory
from tests.core.helpers.builders import build_container


async def test_app_factory_places_container_in_state_and_manages_lifespan() -> None:
    """The app owns exactly the injected container across startup and shutdown."""
    container = build_container()
    app = AppFactory(container).create()

    assert app.state.container is container
    assert not container.is_started

    async with app.router.lifespan_context(app):
        assert container.is_started
        assert container.deribit_client.is_started

    assert not container.is_started


def test_app_factory_uses_injected_application_metadata() -> None:
    """FastAPI metadata is supplied explicitly instead of runtime settings."""
    app = AppFactory(
        build_container(),
        app_name="Collector Test",
        app_version="9.9.9",
    ).create()

    assert app.title == "Collector Test"
    assert app.version == "9.9.9"
