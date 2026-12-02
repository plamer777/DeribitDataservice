"""Navigation actions for `/start` and `/help`."""

from app.bots.telegram.keyboards.prices import ticker_actions_keyboard
from app.bots.telegram.rendering.navigation import NavigationRenderer
from app.bots.telegram.schemas.replies import BotReply


class NavigationHandler:
    """Build welcome and help replies."""

    def __init__(self, renderer: NavigationRenderer) -> None:
        """Store the navigation renderer."""
        self._renderer = renderer

    def start(self) -> BotReply:
        """Return the welcome reply with ticker actions."""
        return BotReply(
            text=self._renderer.render_welcome(),
            keyboard=ticker_actions_keyboard(),
        )

    def help(self) -> BotReply:
        """Return the help reply with ticker actions."""
        return BotReply(
            text=self._renderer.render_help(),
            keyboard=ticker_actions_keyboard(),
        )
