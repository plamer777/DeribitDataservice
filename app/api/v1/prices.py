"""HTTP endpoints for stored price history."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi_pagination import Page, Params

from app.api.dependencies.container import get_price_query_service
from app.api.v1.parameters import PeriodBoundaryQuery, TickerQuery
from app.api.v1.responses import error_responses
from app.application.services.price_query import PriceQueryService
from app.schemas.prices import PriceRecordResponse

router = APIRouter(prefix="/api/v1", tags=["prices"])


@router.get(
    "/prices",
    response_model=Page[PriceRecordResponse],
    summary="Read paginated price history for a ticker",
    responses=error_responses(),
)
async def get_prices(
    ticker: TickerQuery,
    params: Annotated[Params, Depends()],
    service: Annotated[PriceQueryService, Depends(get_price_query_service)],
) -> Page[PriceRecordResponse]:
    """Return one newest-first history page for the requested ticker.

    Args:
        ticker: Index ticker; case and surrounding whitespace are normalized.
        params: Bounded page number and page size.
        service: Application query use case.

    Returns:
        Paginated observations with pagination metadata.

    Raises:
        PriceQueryError: The ticker or pagination parameters are invalid.
    """
    items = await service.get_history(
        ticker,
        limit=params.size,
        offset=params.size * (params.page - 1),
    )
    total = await service.count_history(ticker)

    return Page.create(items, params, total=total)


@router.get(
    "/prices/latest",
    response_model=PriceRecordResponse,
    summary="Read the latest stored price for a ticker",
    responses=error_responses(not_found=True),
)
async def get_latest_price(
    ticker: TickerQuery,
    service: Annotated[PriceQueryService, Depends(get_price_query_service)],
) -> PriceRecordResponse:
    """Return the newest observation for the requested ticker.

    Args:
        ticker: Index ticker; case and surrounding whitespace are normalized.
        service: Application query use case.

    Returns:
        The latest stored observation.

    Raises:
        HTTPException: No observation exists for the ticker.
        PriceQueryError: The ticker is unsupported.
    """
    record = await service.get_latest(ticker)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"no price history for ticker {ticker}",
        )

    return record


@router.get(
    "/prices/by-date",
    response_model=Page[PriceRecordResponse],
    summary="Read paginated price history inside a date range",
    responses=error_responses(),
)
async def get_prices_by_date(
    ticker: TickerQuery,
    date_from: PeriodBoundaryQuery,
    date_to: PeriodBoundaryQuery,
    params: Annotated[Params, Depends()],
    service: Annotated[PriceQueryService, Depends(get_price_query_service)],
) -> Page[PriceRecordResponse]:
    """Return one newest-first page inside the inclusive `[date_from, date_to]`.

    A date without time covers the whole day, and equal boundaries select that
    single day.

    Args:
        ticker: Index ticker; case and surrounding whitespace are normalized.
        date_from: Inclusive period start.
        date_to: Inclusive period end.
        params: Bounded page number and page size.
        service: Application query use case.

    Returns:
        Paginated observations inside the period with pagination metadata.

    Raises:
        PriceQueryError: The ticker, period, or pagination parameters are invalid.
    """
    offset = params.size * (params.page - 1)
    items = await service.get_by_period(
        ticker,
        start=date_from,
        end=date_to,
        limit=params.size,
        offset=offset,
    )
    total = await service.count_by_period(ticker, start=date_from, end=date_to)

    return Page.create(items, params, total=total)
