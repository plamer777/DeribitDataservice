"""Exceptions for application service input validation."""


class PriceQueryError(ValueError):
    """Base error for invalid price query parameters."""


class UnsupportedPriceTickerError(PriceQueryError):
    """The requested ticker is outside the supported domain set."""

    def __init__(self, ticker: object) -> None:
        """Build an error containing the rejected ticker value."""
        super().__init__(f"unsupported ticker: {ticker}")


class InvalidPriceLimitError(PriceQueryError):
    """The requested page limit is not positive."""

    def __init__(self) -> None:
        """Build the fixed limit validation error."""
        super().__init__("limit must be positive")


class InvalidPriceOffsetError(PriceQueryError):
    """The requested page offset is negative."""

    def __init__(self) -> None:
        """Build the fixed offset validation error."""
        super().__init__("offset must be non-negative")


class InvalidPricePeriodError(PriceQueryError):
    """The requested inclusive period ends before it starts."""

    def __init__(self) -> None:
        """Build the fixed period validation error."""
        super().__init__("period end must not be before period start")


class InvalidPricePeriodFormatError(PriceQueryError):
    """A period boundary is neither an ISO 8601 date nor a datetime."""

    def __init__(self, boundary: object) -> None:
        """Build an error containing the rejected period boundary."""
        super().__init__(f"unsupported period boundary: {boundary!r}")
