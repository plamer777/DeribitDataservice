"""Smoke test for the ASGI entrypoint module."""

from fastapi import FastAPI

from app.main import app


def test_main_exposes_fastapi_asgi_application() -> None:
    """The module-level entrypoint is the assembled FastAPI application."""
    assert isinstance(app, FastAPI)
