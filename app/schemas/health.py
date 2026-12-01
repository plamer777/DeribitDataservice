"""Schemas for application health responses."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Readiness response for a started application."""

    model_config = ConfigDict(frozen=True)

    status: Literal["ok"] = "ok"
