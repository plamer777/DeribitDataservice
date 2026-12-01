"""Narrow settings contract required by the Deribit client."""

from typing import Protocol


class DeribitClientSettings(Protocol):
    """Structural view of the settings consumed by `DeribitClient`.

    The client deliberately does not depend on the application-wide settings
    object: composition roots may provide any object with these attributes.

    Attributes:
        DERIBIT_BASE_URL: Base Deribit API URL with a trailing slash.
        DERIBIT_TIMEOUT_SECONDS: Total request timeout.
        DERIBIT_CONNECT_TIMEOUT_SECONDS: Connection establishment timeout.
        DERIBIT_SOCK_READ_TIMEOUT_SECONDS: Socket read timeout.
    """

    DERIBIT_BASE_URL: str
    DERIBIT_TIMEOUT_SECONDS: float
    DERIBIT_CONNECT_TIMEOUT_SECONDS: float
    DERIBIT_SOCK_READ_TIMEOUT_SECONDS: float
