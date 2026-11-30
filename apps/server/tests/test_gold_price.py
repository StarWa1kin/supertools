import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.admin.auth import require_admin
from app.api.router import api_router
from app.core.config import Settings
from app.domains.gold_price import service as gold_price
from app.domains.gold_price.schemas import GoldPriceConfig


@pytest.fixture(autouse=True)
def mock_domestic_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gold_price, "fetch_domestic", AsyncMock(return_value=[]))


def create_service(directory: Path) -> gold_price.GoldPriceService:
    settings = Settings.model_construct(gold_price_data_dir=directory)
    return gold_price.GoldPriceService(settings)


def mock_quote(quoted_at: datetime) -> dict[str, str]:
    return {
        "currency": "CNY",
        "price": "24882.78144",
        "symbol": "XAU",
        "updatedAt": quoted_at.isoformat(),
    }


def test_public_quote_and_admin_config(tmp_path: Path) -> None:
    app = FastAPI()
    app.include_router(api_router, prefix="/api/v1")
    app.state.gold_prices = create_service(tmp_path)
    quote_url = "/api/v1/gold-price/latest"
    config_url = "/api/v1/admin/gold-price/config"
    with TestClient(app) as client:
        assert client.get(quote_url).status_code == 503
        assert client.get(config_url).status_code == 401
        assert client.put(config_url, json={"fetch_interval_seconds": 30}).status_code == 401

        app.dependency_overrides[require_admin] = lambda: "test-admin"
        assert client.get(config_url).json() == {"fetch_interval_seconds": 300}
        for interval in (29, 86401, 30.5, "30", True):
            response = client.put(config_url, json={"fetch_interval_seconds": interval})
            assert response.status_code == 422
        assert client.put(config_url, json={"fetch_interval_seconds": 30}).status_code == 200
        app.state.gold_prices = create_service(tmp_path)
        assert client.get(config_url).json() == {"fetch_interval_seconds": 30}

        quoted_at = datetime.now(UTC)

        async def collect() -> None:
            transport = httpx.MockTransport(
                lambda _: httpx.Response(200, json=mock_quote(quoted_at))
            )
            async with httpx.AsyncClient(transport=transport) as upstream:
                await app.state.gold_prices.collect(upstream)

        asyncio.run(collect())
        response = client.get(quote_url)
        assert response.status_code == 200
        assert response.json()["price_per_gram"] == "800.00"
        assert response.json()["stale"] is False


def test_collectors_share_schedule_and_preserve_last_quote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = create_service(tmp_path)
    second = create_service(tmp_path)
    quoted_at = datetime.now(UTC)
    now = quoted_at.timestamp()
    monkeypatch.setattr(gold_price, "time", lambda: now)
    requests = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal requests
        assert str(request.url) == gold_price.QUOTE_URL
        requests += 1
        if requests == 2:
            raise httpx.ReadTimeout("upstream timed out", request=request)
        timestamp = quoted_at - timedelta(minutes=1) if requests == 3 else quoted_at
        return httpx.Response(200, json=mock_quote(timestamp))

    async def run() -> None:
        nonlocal now
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as upstream:
            await asyncio.gather(first.collect(upstream), second.collect(upstream))
            assert requests == 1
            original = await first.latest()
            assert original is not None
            assert original.price_per_gram == Decimal("800.00")
            assert original.price_per_troy_ounce == Decimal("24882.78")
            assert original.stale is False

            await first.set_config(GoldPriceConfig(fetch_interval_seconds=60))
            now += 59
            assert await second.collect(upstream) == 1
            now += 1
            await second.collect(upstream)
            assert requests == 2
            failed = await first.latest()
            assert failed == original.model_copy(update={"stale": True})

            now += 60
            await second.collect(upstream)
            assert await first.latest() == failed
            now += 60
            await second.collect(upstream)
            recovered = await first.latest()
            assert recovered is not None
            assert recovered.stale is False
            now += 301
            aged = await first.latest()
            assert aged is not None
            assert aged.stale is True

            await first.set_config(GoldPriceConfig(fetch_interval_seconds=86400))
            now = quoted_at.timestamp() + 901
            aged = await second.latest()
            assert aged is not None
            assert aged.stale is True

    asyncio.run(run())


def test_saving_shorter_interval_wakes_running_collector(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = create_service(tmp_path)
    quoted_at = datetime.now(UTC)
    now = quoted_at.timestamp()
    monkeypatch.setattr(gold_price, "time", lambda: now)
    assert service.store.claim_fetch(now - 60)

    async def run() -> None:
        waiting = asyncio.Event()
        fetch_started = asyncio.Event()
        original_collect = service.collect

        async def observe_collect(client: httpx.AsyncClient) -> float:
            delay = await original_collect(client)
            waiting.set()
            return delay

        async def fetch(client: httpx.AsyncClient) -> gold_price.GoldQuote:
            fetch_started.set()
            return gold_price.GoldQuote(
                price_per_gram=Decimal("800.00"),
                price_per_troy_ounce=Decimal("24882.78"),
                quoted_at=quoted_at,
                fetched_at=quoted_at,
            )

        monkeypatch.setattr(service, "collect", observe_collect)
        monkeypatch.setattr(gold_price, "fetch_quote", fetch)
        async with service.collecting():
            await asyncio.wait_for(waiting.wait(), timeout=2)
            assert not fetch_started.is_set()
            await service.set_config(GoldPriceConfig(fetch_interval_seconds=60))
            await asyncio.wait_for(fetch_started.wait(), timeout=2)

    asyncio.run(run())


@pytest.mark.parametrize("changes", [{"currency": "USD"}, {"price": "NaN"}, {"updatedAt": "bad"}])
def test_rejects_invalid_quote(changes: dict[str, str]) -> None:
    payload = mock_quote(datetime.now(UTC)) | changes
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json=payload))

    async def run() -> None:
        async with httpx.AsyncClient(transport=transport) as upstream:
            with pytest.raises(ValidationError):
                await gold_price.fetch_quote(upstream)

    asyncio.run(run())
