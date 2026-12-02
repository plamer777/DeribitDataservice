"""Dependencies shared by Telegram handlers."""

from app.application.services.price_query import PriceQueryService


class TelegramBotContext:
    """Handler dependencies: query use case and display settings."""

    def __init__(self, query_service: PriceQueryService, page_size: int) -> None:
        """Store the read service and history page size.

        Args:
            query_service: Application use case used by all handlers.
            page_size: Number of observations rendered per history page.
        """
        self.query_service = query_service
        self.page_size = page_size
