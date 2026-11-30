import asyncio
import logging
import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, closing, contextmanager, suppress
from datetime import datetime, timedelta
from pathlib import Path
from typing import cast

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.domains.oil_price.calendar import estimate_next_window
from app.domains.oil_price.market import (
    MARKET_INTERVAL,
    MARKET_MAX_AGE,
    MarketPriceBook,
    fetch_market_prices,
    market_quotes,
)
from app.domains.oil_price.schemas import (
    CHINA_TIME,
    FUEL_GRADES,
    FuelQuote,
    LocalNotice,
    NationalNotice,
    Notice,
    OilPriceSnapshot,
    PricePeriod,
    RegionalPrices,
)
from app.domains.oil_price.seed import LOCAL_SEED, NATIONAL_SEED
from app.domains.oil_price.source import LOCAL_FEEDS, NATIONAL_FEED, OfficialFeed, collect_feed

logger = logging.getLogger(__name__)


class OilPriceStore:
    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / "oil-price.sqlite3"

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS oil_notices (
                    scope TEXT NOT NULL, day TEXT NOT NULL, payload TEXT NOT NULL,
                    PRIMARY KEY (scope, day)
                );
                CREATE TABLE IF NOT EXISTS oil_sync (
                    scope TEXT PRIMARY KEY, attempted_at TEXT NOT NULL,
                    checked_at TEXT, failed INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS oil_market (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    attempted_at TEXT NOT NULL, payload TEXT
                );
                """)
            yield connection

    def read(
        self,
    ) -> tuple[
        dict[str, list[Notice]], dict[str, tuple[datetime | None, bool]], MarketPriceBook | None
    ]:
        notices: dict[str, list[Notice]] = {
            **{
                feed.region.id: list(LOCAL_SEED.get(feed.region.id, []))
                for feed in LOCAL_FEEDS
                if feed.region is not None
            },
            "national": list(NATIONAL_SEED),
        }
        status: dict[str, tuple[datetime | None, bool]] = {}
        if not self.path.exists():
            return notices, status, None
        with self.connect() as connection:
            for scope, payload in connection.execute("SELECT scope, payload FROM oil_notices"):
                if scope in notices:
                    model = NationalNotice if scope == "national" else LocalNotice
                    notices[scope].append(model.model_validate_json(payload))
            for scope, checked_at, failed in connection.execute(
                "SELECT scope, checked_at, failed FROM oil_sync"
            ):
                status[scope] = (
                    datetime.fromisoformat(checked_at) if checked_at else None,
                    bool(failed),
                )
            market_row = connection.execute("SELECT payload FROM oil_market WHERE id=1").fetchone()
            market = None
            if market_row and market_row[0]:
                try:
                    market = MarketPriceBook.model_validate_json(market_row[0])
                except ValidationError:
                    logger.warning("Could not read cached 98-octane prices")
        return (
            {
                scope: sorted(
                    {notice.announced_on: notice for notice in records}.values(),
                    key=lambda notice: notice.announced_on,
                    reverse=True,
                )
                for scope, records in notices.items()
            },
            status,
            market,
        )

    def reserve_market_fetch(self, now: datetime) -> bool:
        with self.connect() as connection:
            result = connection.execute(
                """
                INSERT INTO oil_market (id, attempted_at) VALUES (1, ?)
                ON CONFLICT (id) DO UPDATE SET attempted_at=excluded.attempted_at
                WHERE oil_market.attempted_at <= ?
                """,
                (now.isoformat(), (now - MARKET_INTERVAL).isoformat()),
            )
            return result.rowcount == 1

    def save_market(self, book: MarketPriceBook) -> None:
        with self.connect() as connection:
            connection.execute(
                "UPDATE oil_market SET payload=? WHERE id=1 AND attempted_at=?",
                (book.model_dump_json(by_alias=True), book.fetched_at.isoformat()),
            )

    def save(self, scope: str, now: datetime, notices: list[Notice]) -> None:
        with self.connect() as connection:
            state = connection.execute(
                """
                INSERT INTO oil_sync (scope, attempted_at, checked_at, failed)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (scope) DO UPDATE SET
                    attempted_at=excluded.attempted_at,
                    checked_at=COALESCE(excluded.checked_at, oil_sync.checked_at),
                    failed=excluded.failed
                WHERE excluded.attempted_at >= oil_sync.attempted_at
                """,
                (scope, now.isoformat(), now.isoformat() if notices else None, int(not notices)),
            )
            if state.rowcount:
                connection.executemany(
                    "INSERT OR REPLACE INTO oil_notices (scope, day, payload) VALUES (?, ?, ?)",
                    [
                        (scope, notice.announced_on.isoformat(), notice.model_dump_json())
                        for notice in notices
                    ],
                )


def price_period(notice: LocalNotice, previous: LocalNotice | None) -> PricePeriod:
    previous_prices = previous.prices if previous else {}
    return PricePeriod(
        announced_on=notice.announced_on,
        effective_at=notice.effective_at,
        source_url=notice.source_url,
        prices=[
            FuelQuote(
                grade=grade,
                cents_per_liter=notice.prices[grade],
                change_cents_per_liter=(
                    notice.prices[grade] - previous_prices[grade]
                    if grade in previous_prices
                    else None
                ),
            )
            for grade in FUEL_GRADES
            if grade in notice.prices
        ],
    )


def comparable_previous(
    current: LocalNotice,
    previous: LocalNotice | None,
    national_history: list[NationalNotice],
) -> LocalNotice | None:
    if previous and not any(
        previous.announced_on < notice.announced_on < current.announced_on
        and notice.outcome != "unchanged"
        for notice in national_history
    ):
        return previous
    return None


class OilPriceService:
    def __init__(self, settings: Settings) -> None:
        self.store = OilPriceStore(settings.oil_price_data_dir)
        self.interval = settings.oil_price_sync_interval_seconds
        self.sync_enabled = settings.oil_price_sync_enabled
        self.market_enabled = settings.oil_price_market_enabled

    def snapshot(self, now: datetime | None = None) -> OilPriceSnapshot:
        now = (now or datetime.now(CHINA_TIME)).astimezone(CHINA_TIME)
        records, status, market = self.store.read()
        if (
            not self.market_enabled
            or market
            and not (now - MARKET_MAX_AGE <= market.fetched_at <= now)
        ):
            market = None
        national = [
            cast(NationalNotice, notice)
            for notice in records["national"]
            if notice.announced_on <= now.date()
        ]
        latest_adjustment = next(
            (
                notice
                for notice in national
                if notice.outcome != "unchanged" and notice.effective_at <= now
            ),
            None,
        )
        stale_after = now - timedelta(seconds=self.interval * 3)

        def sync_status(scope: str) -> tuple[datetime | None, bool]:
            checked_at, failed = status.get(scope, (None, True))
            return checked_at, failed or checked_at is None or checked_at < stale_after

        regions: list[RegionalPrices] = []
        for feed in LOCAL_FEEDS:
            assert feed.region is not None
            region = feed.region
            available = [
                cast(LocalNotice, notice)
                for notice in records[region.id]
                if notice.announced_on <= now.date()
            ]
            active = [notice for notice in available if notice.effective_at <= now]
            current = active[0] if active else None
            previous = active[1] if len(active) > 1 else None
            pending = next((notice for notice in available if notice.effective_at > now), None)
            checked_at, stale = sync_status(region.id)
            if (
                current
                and latest_adjustment
                and current.announced_on < latest_adjustment.announced_on
            ):
                stale = True
            regions.append(
                RegionalPrices(
                    **region.model_dump(),
                    current=price_period(current, comparable_previous(current, previous, national))
                    if current
                    else None,
                    pending=price_period(pending, comparable_previous(pending, current, national))
                    if pending
                    else None,
                    checked_at=checked_at,
                    stale=stale,
                    market_98_by_city=(
                        market_quotes(region, current, market)
                        if current
                        and "98" not in current.prices
                        and market
                        and (
                            latest_adjustment is None
                            or current.announced_on >= latest_adjustment.announced_on
                        )
                        else {}
                    ),
                )
            )
        return OilPriceSnapshot(
            regions=regions,
            history=national[:6],
            next_window=estimate_next_window(national[0].announced_on, now.date())
            if national
            else None,
            national_stale=sync_status("national")[1],
        )

    async def sync(self, client: httpx.AsyncClient) -> None:
        records, _, _ = await asyncio.to_thread(self.store.read)

        async def sync_feed(feed: OfficialFeed) -> None:
            scope = feed.region.id if feed.region else "national"
            now = datetime.now(CHINA_TIME)
            try:
                notices = await collect_feed(
                    client, feed, {notice.source_url for notice in records[scope]}
                )
            except (httpx.HTTPError, TimeoutError, ValueError) as exc:
                logger.warning("Oil price sync failed for %s (%s)", scope, type(exc).__name__)
                notices = []
            await asyncio.to_thread(self.store.save, scope, now, notices)

        await asyncio.gather(
            *(sync_feed(feed) for feed in (*LOCAL_FEEDS, NATIONAL_FEED)),
            self.sync_market(client),
        )

    async def sync_market(self, client: httpx.AsyncClient) -> None:
        now = datetime.now(CHINA_TIME)
        if not self.market_enabled or not await asyncio.to_thread(
            self.store.reserve_market_fetch, now
        ):
            return
        try:
            book = await fetch_market_prices(client, now)
        except (httpx.HTTPError, TimeoutError, ValueError) as exc:
            logger.warning("98-octane price sync failed (%s)", type(exc).__name__)
            return
        await asyncio.to_thread(self.store.save_market, book)

    async def collect(self) -> None:
        async with httpx.AsyncClient(
            limits=httpx.Limits(max_connections=3),
            timeout=8,
            headers={"User-Agent": "Supertools OilPrice/1.0"},
        ) as client:
            while True:
                try:
                    await self.sync(client)
                except (OSError, sqlite3.Error, ValueError):
                    logger.exception("Could not update the oil price cache")
                await asyncio.sleep(self.interval)

    @asynccontextmanager
    async def collecting(self) -> AsyncIterator[None]:
        task = asyncio.create_task(self.collect()) if self.sync_enabled else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
