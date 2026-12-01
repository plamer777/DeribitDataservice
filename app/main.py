"""ASGI entrypoint for uvicorn."""

from app.application.app_factory import AppFactory

app = AppFactory().create()
