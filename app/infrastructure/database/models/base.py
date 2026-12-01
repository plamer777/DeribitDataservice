"""Base model containing shared fields for all tables."""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime
from sqlmodel import Field, SQLModel


class BaseDBModel(SQLModel):
    """Base class for database models."""

    id: int | None = Field(
        default=None,
        primary_key=True,
        sa_type=BigInteger,
    )

    deleted_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
        nullable=True,
    )
