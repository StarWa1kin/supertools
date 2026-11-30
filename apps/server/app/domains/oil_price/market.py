from datetime import datetime, timedelta
from decimal import Decimal
from typing import Annotated, Literal

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.domains.oil_price.schemas import LocalNotice, MarketFuelQuote, Region
from app.domains.oil_price.source import fetch_once

MARKET_SOURCE_NAME = "极数本源"
MARKET_ENDPOINT = "https://v1.apizero.cn/api/oil-price-forecast?action=price-all"
# The anonymous endpoint allows five calls per day. Leave one call of headroom.
MARKET_INTERVAL = timedelta(hours=6)
MARKET_MAX_AGE = timedelta(hours=24)
YuanPerLiter = Annotated[Decimal, Field(gt=0, lt=100, decimal_places=2)]


class MarketPriceRow(BaseModel):
    gasoline_92: YuanPerLiter = Field(alias="92")
    gasoline_95: YuanPerLiter = Field(alias="95")
    gasoline_98: YuanPerLiter = Field(alias="98")
    diesel_0: YuanPerLiter = Field(alias="0")


class MarketPriceBook(BaseModel):
    fetched_at: datetime
    prices: dict[str, MarketPriceRow]


class MarketResponseData(BaseModel):
    prices: dict[str, object]


class MarketResponse(BaseModel):
    code: Literal[0]
    data: MarketResponseData


async def fetch_market_prices(client: httpx.AsyncClient, fetched_at: datetime) -> MarketPriceBook:
    data, _ = await fetch_once(client, MARKET_ENDPOINT, MARKET_ENDPOINT)
    response = MarketResponse.model_validate_json(data)
    prices: dict[str, MarketPriceRow] = {}
    for scope, row in response.data.prices.items():
        try:
            prices[scope] = MarketPriceRow.model_validate(row)
        except ValidationError:
            continue
    if not prices:
        raise ValueError("No usable market prices")
    return MarketPriceBook(fetched_at=fetched_at, prices=prices)


def market_quotes(
    region: Region, current: LocalNotice, book: MarketPriceBook
) -> dict[str, MarketFuelQuote]:
    quotes: dict[str, MarketFuelQuote] = {}
    for city in region.cities:
        city_name = city.removesuffix("市")
        scope = city_name if city_name in book.prices else region.province
        row = book.prices.get(scope)
        if row is None:
            continue
        # The batch source has no per-row timestamp. Match the active official
        # prices to confirm its adjustment period and the local price zone.
        if (
            int(row.gasoline_92 * 100) != current.prices.get("92")
            or int(row.gasoline_95 * 100) != current.prices.get("95")
            or int(row.diesel_0 * 100) != current.prices.get("0")
        ):
            continue
        quotes[city] = MarketFuelQuote(
            cents_per_liter=int(row.gasoline_98 * 100),
            source_name=MARKET_SOURCE_NAME,
            source_url=MARKET_ENDPOINT,
            scope=region.price_zone if region.price_zone and scope == region.province else scope,
            fetched_at=book.fetched_at,
        )
    return quotes
