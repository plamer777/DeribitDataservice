"""OpenAPI documentation for API error responses."""

from fastapi import status


def error_responses(*, not_found: bool = False) -> dict[int, dict[str, str]]:
    """Build OpenAPI error response docs shared by price endpoints.

    Args:
        not_found: Include the 404 response used by the latest-price endpoint.

    Returns:
        Mapping of status codes to OpenAPI response descriptions.
    """
    responses: dict[int, dict[str, str]] = {
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "description": "Unsupported ticker, invalid period, or invalid pagination",
        },
    }
    if not_found:
        responses[status.HTTP_404_NOT_FOUND] = {
            "description": "No stored observation for the ticker",
        }
    return responses
