"""Query parameter definitions shared by price endpoints."""

from typing import Annotated

from fastapi import Query

TickerQuery = Annotated[
    str,
    Query(
        description="Index ticker, case-insensitive",
        examples=["btc_usd"],
    ),
]

PeriodBoundaryQuery = Annotated[
    str | int | float,
    Query(
        description=(
            "ISO 8601 date/datetime (2024-05-01, 2024-05-01T12:00:00Z) "
            "or UNIX seconds"
        ),
    ),
]
