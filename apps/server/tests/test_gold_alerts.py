import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.domains.codex_watch.reminders import WechatApiError
from app.domains.gold_price.alerts import SPOT_NAME
from app.domains.gold_price.router import router
from app.domains.gold_price.schemas import GoldAlertRequest
from app.domains.gold_price.service import GoldPriceService


@pytest.fixture
def service(tmp_path: Path) -> GoldPriceService:
    return GoldPriceService(
        Settings.model_construct(
            gold_price_data_dir=tmp_path, gold_reminder_template_id="gold-test"
        )
    )


def rule(**changes) -> GoldAlertRequest:
    return GoldAlertRequest.model_validate(
        {
            "code": "mock-code",
            "template_id": "gold-test",
            "name": SPOT_NAME,
            "category": "spot",
            "direction": "below",
            "target": "800.01",
            **changes,
        }
    )


def test_registration_verifies_product_template_and_code(service, monkeypatch):
    app = FastAPI()
    app.state.gold_prices = service
    app.include_router(router)
    wechat = AsyncMock()
    wechat.exchange_code.return_value = "mock-user"
    monkeypatch.setattr(service.alerts, "client", AsyncMock(return_value=wechat))
    payload = rule().model_dump(mode="json")
    with TestClient(app) as api:
        assert api.get("/reminder/config").json() == {"template_id": "gold-test"}
        for changes in (
            {"name": "伪造品种"},
            {"category": "bank"},
            {"target": "1.123"},
            {"target": 0},
            {"direction": "invalid"},
            {"openid": "other-user"},
        ):
            assert api.post("/subscriptions", json=payload | changes).status_code == 422
        assert (
            api.post("/subscriptions", json=payload | {"template_id": "wrong"}).status_code == 400
        )
        wechat.exchange_code.assert_not_called()
        assert api.post("/subscriptions", json=payload).status_code == 201
        assert api.post("/subscriptions", json=payload | {"target": 700}).status_code == 201
        assert [row["target"] for row in service.alerts.pending()] == ["700"]


@pytest.mark.parametrize(("direction", "miss"), [("below", "800.02"), ("above", "800.00")])
def test_only_matching_new_quote_fires_once(service, monkeypatch, direction, miss):
    alerts = service.alerts
    alerts.save("user", rule(direction=direction))
    client = AsyncMock()
    monkeypatch.setattr(alerts, "client", AsyncMock(return_value=client))
    now = datetime.now(UTC)
    key = ("spot", SPOT_NAME)

    async def run():
        await alerts.dispatch({key: (Decimal("800.01"), now - timedelta(days=1))})
        await alerts.dispatch({key: (Decimal(miss), now)})
        await alerts.dispatch({("jewelry", "周大福"): (Decimal("800.01"), now)})
        client.send_subscription.assert_not_called()
        matched = {key: (Decimal("800.01"), now)}
        await asyncio.gather(alerts.dispatch(matched), alerts.dispatch(matched))
        await alerts.dispatch(matched)
        client.send_subscription.assert_awaited_once()
        assert client.send_subscription.await_args.args[3]["amount2"]["value"] == "800.01元"
        assert alerts.pending() == []

    asyncio.run(run())


def test_known_transient_failure_is_retried_and_revoked_permission_removed(service, monkeypatch):
    alerts = service.alerts
    alerts.save("user", rule())
    client = AsyncMock()
    client.send_subscription.side_effect = [
        WechatApiError("busy", -1),
        WechatApiError("refused", 43101),
    ]
    monkeypatch.setattr(alerts, "client", AsyncMock(return_value=client))
    prices = {("spot", SPOT_NAME): (Decimal(700), datetime.now(UTC))}
    asyncio.run(alerts.dispatch(prices))
    assert len(alerts.pending()) == 1
    asyncio.run(alerts.dispatch(prices))
    assert alerts.pending() == []
