import asyncio
import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from time import time

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.domains.gold_price.alerts import SPOT_NAME, GoldAlertRegistrationError, GoldAlerts, Prices
from app.domains.gold_price.domestic import BEIJING, fetch_domestic
from app.domains.gold_price.schemas import (
    DomesticPriceResponse,
    DomesticQuote,
    GoldAlertRequest,
    GoldPriceConfig,
    GoldPriceResponse,
    GoldQuote,
    UpstreamQuote,
)
from app.domains.gold_price.store import GoldPriceStore

logger = logging.getLogger(__name__)
SOURCE_URL = "https://gold-api.com/assets/gold"
QUOTE_URL = "https://api.gold-api.com/price/XAU/CNY"
GRAMS_PER_TROY_OUNCE = Decimal("31.1034768")
PRICE_PRECISION = Decimal("0.01")
RESPONSE_LIMIT = 16 * 1024
REQUEST_TIMEOUT = 8


async def fetch_quote(client: httpx.AsyncClient) -> GoldQuote:
    async with asyncio.timeout(REQUEST_TIMEOUT), client.stream("GET", QUOTE_URL) as response:
        response.raise_for_status()
        body = bytearray()
        async for chunk in response.aiter_bytes():
            body.extend(chunk)
            if len(body) > RESPONSE_LIMIT:
                raise ValueError("gold quote response exceeded size limit")

    data = UpstreamQuote.model_validate_json(body)
    fetched_at = datetime.now(UTC)
    if data.updated_at > fetched_at + timedelta(minutes=1):
        raise ValueError("gold quote timestamp is in the future")
    return GoldQuote(
        price_per_gram=(data.price / GRAMS_PER_TROY_OUNCE).quantize(
            PRICE_PRECISION, rounding=ROUND_HALF_UP
        ),
        price_per_troy_ounce=data.price.quantize(PRICE_PRECISION, rounding=ROUND_HALF_UP),
        quoted_at=data.updated_at.astimezone(UTC),
        fetched_at=fetched_at,
    )


class GoldPriceService:
    def __init__(self, settings: Settings) -> None:
        self.store = GoldPriceStore(
            settings.gold_price_data_dir, settings.gold_price_fetch_interval_seconds
        )
        self.config_changed = asyncio.Event()
        self.alerts = GoldAlerts(self.store, settings)
        self.quotes_ready = asyncio.Event()

    async def latest(self) -> GoldPriceResponse | None:
        row = await asyncio.to_thread(self.store.read)
        if row is None or row["quote"] is None:
            return None
        quote = GoldQuote.model_validate_json(row["quote"])
        max_age = min(900, max(300, 2 * self.store.interval(row)))
        return GoldPriceResponse(
            **quote.model_dump(),
            source="Gold API",
            source_url=SOURCE_URL,
            stale=bool(row["last_attempt_failed"]) or time() - row["quoted_at"] > max_age,
        )

    async def config(self) -> GoldPriceConfig:
        row = await asyncio.to_thread(self.store.read)
        return GoldPriceConfig(fetch_interval_seconds=self.store.interval(row))

    async def domestic(self) -> list[DomesticPriceResponse]:
        today = datetime.now(BEIJING).date()
        result = []
        for row in await asyncio.to_thread(self.store.domestic_rows):
            quote = DomesticQuote.model_validate_json(row["payload"])
            result.append(
                DomesticPriceResponse(
                    **quote.model_dump(),
                    fetched_at=datetime.fromtimestamp(row["fetched_at"], UTC),
                    stale=quote.quote_date < today or row["attempt"] != row["last_attempt"],
                )
            )
        return result

    async def collect_domestic(self, client: httpx.AsyncClient, attempt: float) -> None:
        rows = await fetch_domestic(client)
        await asyncio.to_thread(self.store.save_domestic, attempt, time(), rows)

    async def collect_spot(self, client: httpx.AsyncClient, attempt: float) -> None:
        try:
            quote = await fetch_quote(client)
        except (httpx.HTTPError, TimeoutError, ValueError) as exc:
            logger.warning("Gold price fetch failed error_type=%s", type(exc).__name__)
            quote = None
        await asyncio.to_thread(self.store.finish_fetch, attempt, quote)

    async def set_config(self, config: GoldPriceConfig) -> GoldPriceConfig:
        await asyncio.to_thread(self.store.set_interval, config.fetch_interval_seconds)
        self.config_changed.set()
        return config

    async def collect(self, client: httpx.AsyncClient) -> float:
        row = await asyncio.to_thread(self.store.read)
        now = time()
        if row and row["last_attempt"] is not None:
            delay = row["last_attempt"] + self.store.interval(row) - now
            if delay > 0:
                return delay
        if await asyncio.to_thread(self.store.claim_fetch, now):
            await asyncio.gather(self.collect_spot(client, now), self.collect_domestic(client, now))
            self.quotes_ready.set()
        return 0

    async def alert_prices(self) -> Prices:
        prices = {
            (quote.category, quote.name): (quote.price_per_gram, quote.fetched_at)
            for quote in await self.domestic()
            if not quote.stale
        }
        spot = await self.latest()
        if spot and not spot.stale:
            prices[("spot", SPOT_NAME)] = (spot.price_per_gram, spot.fetched_at)
        return prices

    async def subscribe_alert(self, alert: GoldAlertRequest) -> None:
        client = await self.alerts.client()
        if client is None:
            raise GoldAlertRegistrationError(503, "金价订阅模板或小程序凭据尚未配置")
        if alert.template_id != self.alerts.settings.gold_reminder_template_id:
            raise GoldAlertRegistrationError(400, "提醒模板已变更，请重新打开金价页面")
        if alert.category == "spot":
            known = alert.name == SPOT_NAME
        else:
            known = any(
                row.category == alert.category and row.name == alert.name
                for row in await self.domestic()
            )
        if not known:
            raise GoldAlertRegistrationError(422, "请选择行情列表中的金价品种")
        openid = await client.exchange_code(alert.code)
        await asyncio.to_thread(self.alerts.save, openid, alert)

    async def monitor_alerts(self) -> None:
        while True:
            await self.quotes_ready.wait()
            self.quotes_ready.clear()
            try:
                await self.alerts.dispatch(await self.alert_prices())
            except (sqlite3.Error, OSError, ValueError) as exc:
                logger.warning("Gold alert check failed type=%s", type(exc).__name__)

    async def run(self) -> None:
        async with httpx.AsyncClient(
            follow_redirects=False,
            timeout=REQUEST_TIMEOUT,
            headers={"User-Agent": "Supertools-GoldPrice/1.0", "Accept": "application/json"},
        ) as client:
            while True:
                self.config_changed.clear()
                try:
                    delay = await self.collect(client)
                except (OSError, sqlite3.Error, ValidationError) as exc:
                    logger.warning("Gold price store unavailable error_type=%s", type(exc).__name__)
                    delay = 30
                if delay > 0:
                    with suppress(TimeoutError):
                        await asyncio.wait_for(self.config_changed.wait(), timeout=min(delay, 30))

    @asynccontextmanager
    async def collecting(self) -> AsyncIterator[None]:
        tasks = [asyncio.create_task(self.run())]
        if self.alerts.settings.gold_reminder_template_id:
            tasks.append(asyncio.create_task(self.monitor_alerts()))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
