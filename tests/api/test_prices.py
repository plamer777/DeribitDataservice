"""Integration tests for the price history HTTP endpoints."""

from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest

from app.domain.ticker import IndexTicker
from tests.api.helpers.builders import unix_seconds
from tests.infrastructure.database.fixtures.database import SeedPriceHistory
from tests.infrastructure.database.helpers.builders import (
    build_price_history,
    build_price_history_series,
)


async def test_prices_returns_newest_first_page_with_metadata(
    api_client: httpx.AsyncClient,
    seed_price_history: SeedPriceHistory,
) -> None:
    """History is paginated, newest first, and reports total/page metadata."""
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal(f"{timestamp}.1"),
                timestamp=timestamp,
            )
            for timestamp in (100, 200, 300)
        ]
    )

    response = await api_client.get(
        "/api/v1/prices",
        params={"ticker": "btc_usd", "page": 1, "size": 2},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert body["page"] == 1
    assert body["size"] == 2
    assert body["pages"] == 2
    assert [item["timestamp"] for item in body["items"]] == [300, 200]
    assert body["items"][0]["ticker"] == "btc_usd"
    assert Decimal(body["items"][0]["price"]) == Decimal("300.1")


async def test_prices_second_page_returns_remaining_records(
    api_client: httpx.AsyncClient,
    seed_price_history: SeedPriceHistory,
) -> None:
    """The page parameter offsets into the same newest-first ordering."""
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.ETH_USD,
                price=Decimal(f"{timestamp}.1"),
                timestamp=timestamp,
            )
            for timestamp in (100, 200, 300)
        ]
    )

    response = await api_client.get(
        "/api/v1/prices",
        params={"ticker": "eth_usd", "page": 2, "size": 2},
    )

    assert response.status_code == 200
    assert [item["timestamp"] for item in response.json()["items"]] == [100]


async def test_prices_returns_empty_page_for_ticker_without_history(
    api_client: httpx.AsyncClient,
) -> None:
    """An empty history is a successful response, not an error."""
    response = await api_client.get("/api/v1/prices", params={"ticker": "btc_usd"})

    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert response.json()["items"] == []


@pytest.mark.parametrize("size", [0, 101])
async def test_prices_rejects_out_of_range_page_size(
    size: int,
    api_client: httpx.AsyncClient,
) -> None:
    """Page size is bounded by the configured maximum."""
    response = await api_client.get(
        "/api/v1/prices",
        params={"ticker": "btc_usd", "size": size},
    )

    assert response.status_code == 422
    assert len(response.json()["detail"]) == 1


async def test_prices_rejects_unsupported_ticker(api_client: httpx.AsyncClient) -> None:
    """An unsupported ticker is translated into a 422 application error."""
    response = await api_client.get("/api/v1/prices", params={"ticker": "xau_usd"})

    assert response.status_code == 422
    assert "xau_usd" in response.json()["detail"]


async def test_prices_requires_ticker(api_client: httpx.AsyncClient) -> None:
    """The ticker query parameter is mandatory."""
    response = await api_client.get("/api/v1/prices")

    assert response.status_code == 422


async def test_latest_returns_newest_observation(
    api_client: httpx.AsyncClient,
    seed_price_history: SeedPriceHistory,
) -> None:
    """The latest endpoint returns the observation with the greatest timestamp."""
    await seed_price_history(
        build_price_history_series(
            IndexTicker.BTC_USD,
            [(100, Decimal("100.1")), (300, Decimal("300.3"))],
        )
    )

    response = await api_client.get(
        "/api/v1/prices/latest",
        params={"ticker": "BTC_USD"},
    )

    assert response.status_code == 200
    assert response.json()["timestamp"] == 300
    assert Decimal(response.json()["price"]) == Decimal("300.3")


async def test_latest_returns_404_without_history(api_client: httpx.AsyncClient) -> None:
    """A ticker without stored observations yields 404."""
    response = await api_client.get(
        "/api/v1/prices/latest",
        params={"ticker": "eth_usd"},
    )

    assert response.status_code == 404


async def test_by_date_uses_inclusive_whole_day_for_equal_dates(
    api_client: httpx.AsyncClient,
    seed_price_history: SeedPriceHistory,
) -> None:
    """Two equal dates select 00:00:00 through 23:59:59 of that day."""
    day_start = unix_seconds(datetime(2024, 5, 1, tzinfo=UTC))
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal(f"{timestamp}.1"),
                timestamp=timestamp,
            )
            for timestamp in (
                day_start - 1,
                day_start,
                day_start + 43_200,
                day_start + 86_399,
                day_start + 86_400,
            )
        ]
    )

    response = await api_client.get(
        "/api/v1/prices/by-date",
        params={
            "ticker": "btc_usd",
            "date_from": "2024-05-01",
            "date_to": "2024-05-01",
            "size": 10,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert [item["timestamp"] for item in body["items"]] == [
        day_start + 86_399,
        day_start + 43_200,
        day_start,
    ]


async def test_by_date_accepts_unix_seconds_as_query_strings(
    api_client: httpx.AsyncClient,
    seed_price_history: SeedPriceHistory,
) -> None:
    """UNIX seconds arrive as strings from HTTP and still select the instant."""
    timestamp = 1_700_000_000
    await seed_price_history(
        [
            build_price_history(
                ticker=IndexTicker.BTC_USD,
                price=Decimal("100.1"),
                timestamp=timestamp,
            )
        ]
    )

    response = await api_client.get(
        "/api/v1/prices/by-date",
        params={
            "ticker": "btc_usd",
            "date_from": str(timestamp),
            "date_to": str(timestamp),
        },
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


async def test_by_date_rejects_inverted_period(
    api_client: httpx.AsyncClient,
) -> None:
    """An end date before the start date is a 422 application error."""
    response = await api_client.get(
        "/api/v1/prices/by-date",
        params={
            "ticker": "btc_usd",
            "date_from": "2024-05-02",
            "date_to": "2024-05-01",
        },
    )

    assert response.status_code == 422


async def test_by_date_rejects_unparsable_date(
    api_client: httpx.AsyncClient,
) -> None:
    """Free-text period boundaries are rejected as 422."""
    response = await api_client.get(
        "/api/v1/prices/by-date",
        params={
            "ticker": "btc_usd",
            "date_from": "not-a-date",
            "date_to": "2024-05-01",
        },
    )

    assert response.status_code == 422


async def test_openapi_documents_price_endpoints(api_client: httpx.AsyncClient) -> None:
    """OpenAPI exposes the endpoints and bounded pagination parameters."""
    schema = (await api_client.get("/openapi.json")).json()
    paths = schema["paths"]

    assert {
        "/api/v1/prices",
        "/api/v1/prices/latest",
        "/api/v1/prices/by-date",
    } <= set(paths)

    parameters = {
        parameter["name"]: parameter
        for parameter in paths["/api/v1/prices"]["get"]["parameters"]
    }
    assert parameters["ticker"]["required"] is True
    assert parameters["page"]["schema"]["minimum"] == 1
    assert parameters["size"]["schema"]["maximum"] == 100
