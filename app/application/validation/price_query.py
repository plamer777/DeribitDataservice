"""Validation of price query parameters before touching persistence."""

from app.application.exceptions import InvalidPriceLimitError, InvalidPriceOffsetError


class PriceQueryValidator:
    """Reject query parameters that cannot form a bounded deterministic read."""

    def validate_pagination(self, *, limit: int, offset: int) -> None:
        """Reject non-positive limits and negative offsets.

        Raises:
            InvalidPriceLimitError: The page size is zero or negative.
            InvalidPriceOffsetError: The page offset is negative.
        """
        if limit <= 0:
            raise InvalidPriceLimitError
        if offset < 0:
            raise InvalidPriceOffsetError
