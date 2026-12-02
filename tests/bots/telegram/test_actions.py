"""Tests for decomposed Telegram actions."""

import pytest

from app.bots.telegram.actions.callbacks.router import CallbackRouter
from app.bots.telegram.actions.commands.fallback import FallbackHandler
from app.bots.telegram.actions.commands.history import HistoryHandler
from app.bots.telegram.actions.commands.navigation import NavigationHandler
from app.bots.telegram.actions.commands.period import PricesByDateHandler
from app.bots.telegram.actions.commands.price import PriceHandler
from app.bots.telegram.exceptions import StaleCallbackError
from app.bots.telegram.rendering.history import HistoryRenderer
from app.bots.telegram.rendering.navigation import NavigationRenderer
from app.bots.telegram.rendering.period import PeriodRenderer
from app.bots.telegram.rendering.price import PriceRenderer
from app.domain.ticker import IndexTicker
from tests.bots.telegram.helpers.builders import build_context
from tests.bots.telegram.helpers.factories import build_record


async def test_price_action_keyboard_and_explicit_ticker() -> None:
    """Price action returns keyboard without ticker and queries with one."""
    context = build_context()
    action = PriceHandler(context, PriceRenderer())

    keyboard_reply = await action.handle([])
    assert keyboard_reply.keyboard is not None
    context.query_service.get_latest.assert_not_awaited()

    context.query_service.get_latest.return_value = build_record(IndexTicker.ETH_USD)
    reply = await action.handle(["eth_usd"])
    context.query_service.get_latest.assert_awaited_once_with(IndexTicker.ETH_USD)
    assert "ETH_USD" in reply.text


async def test_history_action_paginates() -> None:
    """History action maps page to limit/offset and pagination keyboard."""
    context = build_context()
    context.query_service.get_history.return_value = [build_record()]
    context.query_service.count_history.return_value = 6
    reply = await HistoryHandler(context, HistoryRenderer()).handle(["btc_usd", "2"])

    assert context.query_service.get_history.await_args.kwargs["offset"] == 5
    assert reply.keyboard is not None
    assert "Страница 2/2" in reply.text


async def test_period_action_uses_single_date_for_both_boundaries() -> None:
    """By-date action resolves one date to the whole day."""
    context = build_context()
    context.query_service.get_by_period.return_value = [build_record()]
    context.query_service.count_by_period.return_value = 1
    reply = await PricesByDateHandler(context, PeriodRenderer()).handle(
        ["btc_usd", "2024-05-01"]
    )

    assert context.query_service.get_by_period.await_args.kwargs["start"] == "2024-05-01"
    assert context.query_service.get_by_period.await_args.kwargs["end"] == "2024-05-01"
    assert "BTC_USD" in reply.text


async def test_callback_router_dispatches_all_payloads() -> None:
    """Callback router dispatches latest, history, and range payloads."""
    context = build_context()
    context.query_service.get_latest.return_value = build_record()
    context.query_service.get_history.return_value = [build_record()]
    context.query_service.count_history.return_value = 1
    context.query_service.get_by_period.return_value = [build_record()]
    context.query_service.count_by_period.return_value = 1
    router = CallbackRouter(
        PriceHandler(context, PriceRenderer()),
        HistoryHandler(context, HistoryRenderer()),
        PricesByDateHandler(context, PeriodRenderer()),
    )

    await router.handle("latest:btc_usd")
    await router.handle("hist:btc_usd:1")
    await router.handle("range:btc_usd:1:1714521600:1714607999")

    with pytest.raises(StaleCallbackError):
        await router.handle("stale")


def test_fallback_actions_always_return_a_reply() -> None:
    """Fallback actions cover unknown commands, text, and media."""
    action = FallbackHandler(NavigationRenderer())

    assert "Команды" in action.unknown_text("/unknown").text
    assert "Не понял" in action.unknown_text("hello").text
    assert "текстовыми командами" in action.unsupported_content().text




async def test_history_clamps_out_of_range_page() -> None:
    """A stale page beyond the last page is clamped to the last page."""
    context = build_context()
    context.query_service.count_history.return_value = 6
    context.query_service.get_history.return_value = [build_record()]

    reply = await HistoryHandler(context, HistoryRenderer()).handle_page(
        IndexTicker.BTC_USD,
        999,
    )

    assert context.query_service.get_history.await_args.kwargs["offset"] == 5
    assert "Страница 2/2" in reply.text


@pytest.mark.parametrize(
    "payload",
    [
        "",
        "latest",
        "latest:btc_usd:extra",
        "hist",
        "hist:btc_usd",
        "hist:btc_usd:1:extra",
        "range:btc_usd:1:1714521600",
        "range:btc_usd:1:1714521600:1714607999:extra",
        "stale",
    ],
)
async def test_callback_router_rejects_malformed_payloads(payload: str) -> None:
    """Wrong command or wrong arity is a stale callback, not IndexError."""
    context = build_context()
    router = CallbackRouter(
        PriceHandler(context, PriceRenderer()),
        HistoryHandler(context, HistoryRenderer()),
        PricesByDateHandler(context, PeriodRenderer()),
    )

    with pytest.raises(StaleCallbackError):
        await router.handle(payload)


def test_navigation_actions_return_keyboards() -> None:
    """Start/help actions build welcome/help replies with ticker buttons."""
    action = NavigationHandler(NavigationRenderer())

    assert action.start().keyboard is not None
    assert action.help().keyboard is not None


async def test_history_action_without_ticker_returns_keyboard() -> None:
    """History without ticker opens the selector and does not query."""
    context = build_context()
    reply = await HistoryHandler(context, HistoryRenderer()).handle([])

    assert reply.keyboard is not None
    context.query_service.get_history.assert_not_awaited()
    context.query_service.count_history.assert_not_awaited()
