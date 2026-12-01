"""Base model containing shared fields for all tables."""

from sqlalchemy import BigInteger, Column, Identity
from sqlmodel import Field, SQLModel


class BaseDBModel(SQLModel):
    """Base class for database models."""

    id: int | None = Field(
        default=None,
        sa_column=Column(
            BigInteger,
            Identity(),
            primary_key=True,
        ),
    )
