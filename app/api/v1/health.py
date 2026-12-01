"""Application readiness endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies.container import get_container
from app.core.container import Container
from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(
    container: Annotated[Container, Depends(get_container)],
) -> HealthResponse:
    """Report readiness once the container lifecycle has started.

    Args:
        container: Application composition root injected through FastAPI.

    Returns:
        Successful readiness response.

    Raises:
        HTTPException: The application lifecycle has not started.
    """
    if not container.is_started:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Application lifecycle is not started",
        )

    return HealthResponse()
