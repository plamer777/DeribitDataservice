"""Tests for decomposed Telegram renderers."""

from decimal import Decimal

from app.bots.telegram.keyboards.prices import history_keyboard
from app.bots.telegram.rendering.errors import ErrorRenderer
from app.bots.telegram.rendering.history import HistoryRenderer
from app.bots.telegram.rendering.navigation import NavigationRenderer
from app.bots.telegram.rendering.period import PeriodRenderer
from app.bots.telegram.rendering.price import PriceRenderer
from app.domain.ticker import IndexTicker
from tests.bots.telegram.helpers.factories import build_record


def test_navigation_lists_commands_and_dates() -> None:
    """Welcome/help expose commands, tickers, and date formats."""
    renderer = NavigationRenderer()

    assert "btc_usd" in renderer.render_welcome()
    assert "2024-05-01" in renderer.render_help()


def test_price_render_values_and_empty_state() -> None:
    """Price renderer covers populated and empty observations."""
    price = PriceRenderer()

    assert "Данных пока нет" in price.render(IndexTicker.BTC_USD, None)
    assert "Цена: <code>60059.33</code>" in price.render(IndexTicker.BTC_USD, build_record())


def test_history_and_period_render_pagination_and_escape() -> None:
    """History/period include pagination and escape dynamic text."""
    history = HistoryRenderer().render(
        IndexTicker.BTC_USD,
        [build_record()],
        page=1,
        total=6,
        page_size=5,
    )
    period = PeriodRenderer().render(
        IndexTicker.BTC_USD,
        [build_record()],
        period="<script>",
        page=1,
        total=1,
        page_size=5,
    )

    assert "Страница 1/2 · всего 6" in history
    assert "<script>" not in period
    assert "&lt;script&gt;" in period


def test_error_renderer_formats_and_escapes() -> None:
    """Error renderer escapes text and has a generic fallback."""
    renderer = ErrorRenderer()

    assert "&lt;script&gt;" in renderer.render("<script>")
    assert "Не удалось выполнить" in renderer.render_unavailable()


def test_price_formatting_handles_integer_and_trailing_zeros() -> None:
    """Decimal is rendered fixed-point without trailing zeros."""
    from app.bots.telegram.rendering.common import format_price

    assert format_price(Decimal("5")) == "5"
    assert format_price(Decimal("60059.3300")) == "60059.33"


def test_period_range_is_human_readable() -> None:
    """Period label uses DD.MM.YYYY HH:MM UTC instead of raw timestamps."""
    from app.bots.telegram.rendering.common import format_period_range

    assert format_period_range(1_796_214_831, 1_796_218_431) == (
        "02.12.2026 12:33 — 02.12.2026 13:33 UTC"
    )


def test_empty_history_and_period_and_zero_pages() -> None:
    """Empty renderers and zero-total pagination are handled explicitly."""
    history = HistoryRenderer().render(
        IndexTicker.BTC_USD,
        [],
        page=1,
        total=0,
        page_size=5,
    )
    period = PeriodRenderer().render(
        IndexTicker.BTC_USD,
        [],
        period="2024-05-01",
        page=1,
        total=0,
        page_size=5,
    )

    assert "Данных пока нет" in history
    assert "За этот период данных нет" in period

    from app.bots.telegram.rendering.common import page_count

    assert page_count(0, 5) == 0


def test_history_keyboard_pagination_boundaries() -> None:
    """Single page has no keyboard; first/last pages have one direction."""
    assert history_keyboard(IndexTicker.BTC_USD, page=1, total_pages=1) is None

    first = history_keyboard(IndexTicker.BTC_USD, page=1, total_pages=2)
    last = history_keyboard(IndexTicker.BTC_USD, page=2, total_pages=2)

    assert first is not None
    assert len(first.keyboard[0]) == 1
    assert last is not None
    assert len(last.keyboard[0]) == 1
