from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class UpstreamQuote(BaseModel):
    symbol: Literal["XAU"]
    currency: Literal["CNY"]
    price: Decimal = Field(gt=0, le=100_000_000)
    updated_at: AwareDatetime = Field(alias="updatedAt")


class GoldQuote(BaseModel):
    symbol: Literal["XAU"] = "XAU"
    currency: Literal["CNY"] = "CNY"
    price_per_gram: Decimal
    price_per_troy_ounce: Decimal
    quoted_at: AwareDatetime
    fetched_at: AwareDatetime


class GoldPriceResponse(GoldQuote):
    source: str
    source_url: str
    stale: bool


class DomesticQuote(BaseModel):
    category: Literal["bank", "jewelry", "recycling"]
    name: str = Field(min_length=1, max_length=48)
    price_per_gram: Decimal = Field(gt=0, le=100_000, max_digits=10, decimal_places=4)
    quote_date: date
    source_url: str


class DomesticPriceResponse(DomesticQuote):
    fetched_at: AwareDatetime
    stale: bool


class GoldPriceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fetch_interval_seconds: int = Field(strict=True, ge=30, le=86400)


class GoldAlertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    code: str = Field(min_length=1, max_length=256)
    template_id: str = Field(min_length=1, max_length=256)
    category: Literal["spot", "bank", "jewelry", "recycling"]
    name: str = Field(min_length=1, max_length=48)
    direction: Literal["above", "below"]
    target: Decimal = Field(gt=0, le=100000, decimal_places=2)


class GoldAlertConfig(BaseModel):
    template_id: str | None = None
