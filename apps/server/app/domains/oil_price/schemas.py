from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, Field

CHINA_TIME = timezone(timedelta(hours=8))
FuelGrade = Literal["92", "95", "98", "89", "0", "-10", "-20", "-35", "-50"]
FUEL_GRADES: tuple[FuelGrade, ...] = ("92", "95", "98", "0", "89", "-10", "-20", "-35", "-50")
CentsPerLiter = Annotated[int, Field(gt=0, lt=10000)]


class Notice(BaseModel):
    announced_on: date
    effective_at: datetime
    source_url: str


class LocalNotice(Notice):
    prices: dict[FuelGrade, CentsPerLiter]


class NationalNotice(Notice):
    outcome: Literal["up", "down", "unchanged"]
    gasoline_yuan_per_ton: int
    diesel_yuan_per_ton: int


class FuelQuote(BaseModel):
    grade: FuelGrade
    cents_per_liter: CentsPerLiter
    change_cents_per_liter: int | None


class MarketFuelQuote(BaseModel):
    cents_per_liter: CentsPerLiter
    source_name: str
    source_url: str
    scope: str
    fetched_at: datetime


class PricePeriod(Notice):
    prices: list[FuelQuote]


class Region(BaseModel):
    id: str
    province: str
    cities: tuple[str, ...]
    price_zone: str | None = None
    source_name: str


class RegionalPrices(Region):
    current: PricePeriod | None
    pending: PricePeriod | None
    checked_at: datetime | None
    stale: bool
    market_98_by_city: dict[str, MarketFuelQuote] = Field(default_factory=dict)


class OilPriceSnapshot(BaseModel):
    regions: list[RegionalPrices]
    history: list[NationalNotice]
    next_window: date | None
    national_stale: bool


def effective_at_midnight(announced_on: date) -> datetime:
    return datetime.combine(announced_on + timedelta(days=1), datetime.min.time(), CHINA_TIME)
