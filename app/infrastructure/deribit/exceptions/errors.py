"""Exceptions for the Deribit integration boundary."""


class DeribitError(Exception):
    """Base exception for Deribit integration."""

    default_message = "Deribit integration failed"

    def __init__(self, detail: str | None = None) -> None:
        """Build a concise exception message with optional machine detail.

        Args:
            detail: Short diagnostic detail appended to the default message.
        """
        message = self.default_message
        if detail is not None:
            message = f"{message}: {detail}"

        super().__init__(message)


class DeribitRequestError(DeribitError):
    """Request failed due to a permanent client-side or API error."""

    default_message = "Deribit request failed"


class DeribitUnavailableError(DeribitError):
    """Deribit request failed due to a transient error."""

    default_message = "Deribit is temporarily unavailable"

    def __init__(
        self,
        detail: str | None = None,
        retry_after: float | None = None,
    ) -> None:
        """Store transient failure details and an optional server retry hint.

        Args:
            detail: Short diagnostic detail appended to the default message.
            retry_after: Server-provided retry delay in seconds, when present.
        """
        super().__init__(detail)
        self.retry_after = retry_after


class DeribitClientStateError(DeribitError):
    """Deribit client was used outside its managed lifecycle."""

    default_message = "Deribit client is not started"


class DeribitResponseError(DeribitError):
    """Deribit returned an invalid or unexpected response."""

    default_message = "Deribit returned an invalid response"


class InvalidDeribitRPCOutcomeError(ValueError):
    """The JSON-RPC envelope does not contain exactly one outcome."""

    def __init__(self) -> None:
        """Build the fixed outcome validation error."""
        super().__init__("response must contain exactly one of result or error")
