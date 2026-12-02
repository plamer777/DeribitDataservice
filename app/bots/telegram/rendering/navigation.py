"""Welcome and help renderers."""

from html import escape

from app.domain.ticker import IndexTicker


class NavigationRenderer:
    """Render the static navigation texts."""

    def render_welcome(self) -> str:
        """Render the `/start` greeting."""
        tickers = ", ".join(ticker.value for ticker in IndexTicker)
        return (
            "<b>Deribit Market Data</b>\n"
            "Показываю сохранённые индексные цены BTC/ETH.\n\n"
            "Команды:\n"
            "/latest [ticker] — последняя цена по тикеру\n"
            "/prices [ticker] [page] — все сохранённые данные\n"
            "/by_date [ticker] [date_from] [date_to] — диапазон\n\n"
            f"Доступные тикеры: <code>{escape(tickers)}</code>\n"
            "Выберите действие кнопкой ниже."
        )

    def render_help(self) -> str:
        """Render command help with accepted date formats."""
        tickers = ", ".join(ticker.value for ticker in IndexTicker)
        return (
            "<b>Команды</b>\n"
            "/latest [ticker] — последняя цена по тикеру\n"
            "/prices [ticker] [page] — все сохранённые данные, новые записи первыми\n"
            "/by_date [ticker] [date_from] [date_to] — включительный диапазон\n\n"
            f"Тикеры: <code>{escape(tickers)}</code>\n"
            "Даты: <code>2024-05-01</code>, <code>2024-05-01T12:00:00Z</code> "
            "или UNIX seconds. Одна дата означает весь день."
        )
