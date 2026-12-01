from app.core.settings import Settings, get_settings


class Container:
    """Owns the application's primary instances, created lazily on first access."""

    def __init__(self, config: Settings | None = None) -> None:
        """Store settings and prepare factories without building clients yet.

        Args:
            config: Settings to wire; the shared `settings` is used when omitted.
        """
        self._settings = config or get_settings()
