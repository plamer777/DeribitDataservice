"""Exceptions for composition-root lifecycle misuse."""


class ContainerError(Exception):
    """Base exception for container lifecycle errors."""


class ContainerNotStartedError(ContainerError):
    """A loop-bound dependency was requested before container startup."""

    def __init__(self, dependency_name: str) -> None:
        """Build an error naming the unavailable dependency.

        Args:
            dependency_name: Public container property that was requested early.
        """
        super().__init__(
            f"Container is not started; {dependency_name} is unavailable",
        )
