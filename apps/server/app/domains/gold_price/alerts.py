import asyncio
import logging
import sqlite3
from datetime import datetime
from decimal import Decimal
from time import time
from uuid import uuid4

import httpx

from app.core.config import Settings
from app.domains.codex_watch.reminders import WechatApiError, WechatClient
from app.domains.codex_watch.store import get_codex_watch_store
from app.domains.gold_price.domestic import BEIJING
from app.domains.gold_price.schemas import GoldAlertRequest
from app.domains.gold_price.store import GoldPriceStore

logger = logging.getLogger(__name__)
SPOT_NAME = "国际现货黄金"
type Prices = dict[tuple[str, str], tuple[Decimal, datetime]]


class GoldAlertRegistrationError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class GoldAlerts:
    def __init__(self, store: GoldPriceStore, settings: Settings) -> None:
        self.store = store
        self.settings = settings

    async def client(self) -> WechatClient | None:
        if not self.settings.gold_reminder_template_id:
            return None
        credentials = (await get_codex_watch_store().load()).reminder
        if not credentials.app_id or not credentials.app_secret:
            return None
        return WechatClient(credentials)

    @staticmethod
    def ensure_table(db: sqlite3.Connection) -> None:
        db.execute("""
            CREATE TABLE IF NOT EXISTS gold_alerts (
                id TEXT PRIMARY KEY, openid TEXT NOT NULL, template TEXT NOT NULL,
                category TEXT NOT NULL, name TEXT NOT NULL, direction TEXT NOT NULL,
                target TEXT NOT NULL, created REAL NOT NULL, state TEXT NOT NULL,
                UNIQUE(openid, template, category, name, direction)
            )
        """)

    def save(self, openid: str, alert: GoldAlertRequest) -> None:
        with self.store.connect() as db:
            self.ensure_table(db)
            db.execute(
                """
                INSERT INTO gold_alerts VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending')
                ON CONFLICT(openid, template, category, name, direction) DO UPDATE SET
                    id=excluded.id, target=excluded.target,
                    created=excluded.created, state='pending'
                """,
                (
                    uuid4().hex,
                    openid,
                    alert.template_id,
                    alert.category,
                    alert.name,
                    alert.direction,
                    str(alert.target),
                    time(),
                ),
            )

    def pending(self) -> list[sqlite3.Row]:
        with self.store.connect() as db:
            self.ensure_table(db)
            return db.execute(
                "SELECT * FROM gold_alerts WHERE state='pending' AND template=?",
                (self.settings.gold_reminder_template_id,),
            ).fetchall()

    def transition(self, identifier: str, old: str, new: str) -> bool:
        with self.store.connect() as db:
            if new == "finished":
                cursor = db.execute(
                    "DELETE FROM gold_alerts WHERE id=? AND state=?", (identifier, old)
                )
            else:
                cursor = db.execute(
                    "UPDATE gold_alerts SET state=? WHERE id=? AND state=?", (new, identifier, old)
                )
            return cursor.rowcount == 1

    async def dispatch(self, prices: Prices) -> None:
        if not prices:
            return
        alerts = await asyncio.to_thread(self.pending)
        if not alerts:
            return
        client = await self.client()
        if client is None:
            return
        for alert in alerts:
            quote = prices.get((alert["category"], alert["name"]))
            if quote is None:
                continue
            price, fetched_at = quote
            target = Decimal(alert["target"])
            reached = price >= target if alert["direction"] == "above" else price <= target
            if not reached or fetched_at.timestamp() < alert["created"]:
                continue
            identifier = alert["id"]
            if not await asyncio.to_thread(self.transition, identifier, "pending", "sending"):
                continue
            try:
                await client.send_subscription(
                    alert["openid"],
                    alert["template"],
                    "pages/gold-price/index",
                    {
                        self.settings.gold_reminder_product_key: {"value": alert["name"][:20]},
                        self.settings.gold_reminder_price_key: {"value": f"{price:.2f}元"},
                        self.settings.gold_reminder_time_key: {
                            "value": datetime.now(BEIJING).strftime("%Y-%m-%d %H:%M")
                        },
                    },
                )
                state = "finished"
            except WechatApiError as exc:
                state = "finished" if exc.errcode in {43101, 40003} else "pending"
                logger.warning("Gold notification rejected errcode=%s", exc.errcode)
            except (httpx.ConnectError, httpx.ConnectTimeout):
                state = "pending"
            except (httpx.HTTPError, ValueError):
                # WeChat may already have delivered the message before a response was lost.
                state = "uncertain"
                logger.warning("Gold notification delivery outcome unknown")
            await asyncio.to_thread(self.transition, identifier, "sending", state)
