"""Renderer for user-facing errors."""

from html import escape


class ErrorRenderer:
    """Render safe HTML error messages."""

    def render(self, message: str) -> str:
        """Render a known application error."""
        return f"<b>Ошибка</b>\n<code>{escape(message)}</code>"

    def render_unavailable(self) -> str:
        """Render a generic unexpected-error message."""
        return "<b>Ошибка</b>\nНе удалось выполнить запрос. Попробуйте позже."
