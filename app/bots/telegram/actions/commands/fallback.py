"""Fallback actions for unknown text and media."""

from app.bots.telegram.keyboards.prices import ticker_actions_keyboard
from app.bots.telegram.rendering.navigation import NavigationRenderer
from app.bots.telegram.schemas.replies import BotReply


class FallbackHandler:
    """Build replies for unsupported input."""

    def __init__(self, renderer: NavigationRenderer) -> None:
        """Store the navigation renderer."""
        self._renderer = renderer

    def unknown_text(self, text: str) -> BotReply:
        """Reply to an unknown command or plain text."""
        if text.strip().startswith("/"):
            message = self._renderer.render_help()
        else:
            message = (
                "Не понял сообщение. Используйте команды из /help "
                "или выберите действие кнопкой ниже."
            )
        return BotReply(text=message, keyboard=ticker_actions_keyboard())

    def unsupported_content(self) -> BotReply:
        """Reply to media and other non-text messages."""
        return BotReply(
            text="Бот работает с текстовыми командами. Используйте /help.",
            keyboard=ticker_actions_keyboard(),
        )
