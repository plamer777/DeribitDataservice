"""Exceptions for logging configuration."""


class UnknownLogLevelError(ValueError):
    """Configured logging level is not a standard logging level name."""

    def __init__(self, level: str) -> None:
        """Build an error naming the rejected logging level.

        Args:
            level: Unsupported logging level name.
        """
        super().__init__(f"Unknown log level: {level}")
