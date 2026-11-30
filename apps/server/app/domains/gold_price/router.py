import sqlite3
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError

from app.admin.auth import require_admin
from app.domains.codex_watch.reminders import WechatApiError
from app.domains.gold_price.alerts import GoldAlertRegistrationError
from app.domains.gold_price.schemas import (
    DomesticPriceResponse,
    GoldAlertConfig,
    GoldAlertRequest,
    GoldPriceConfig,
    GoldPriceResponse,
)
from app.domains.gold_price.service import GoldPriceService

router = APIRouter()
admin_router = APIRouter(dependencies=[Depends(require_admin)])


async def get_gold_price_service(request: Request) -> GoldPriceService:
    return request.app.state.gold_prices


@router.get("/latest", response_model=GoldPriceResponse)
async def latest_price(
    service: Annotated[GoldPriceService, Depends(get_gold_price_service)],
) -> GoldPriceResponse:
    try:
        quote = await service.latest()
    except (OSError, sqlite3.Error, ValidationError) as exc:
        raise HTTPException(503, "金价暂时无法读取，请稍后再试") from exc
    if quote is None:
        raise HTTPException(503, "暂未取得金价，请稍后刷新")
    return quote


@router.get("/domestic", response_model=list[DomesticPriceResponse])
async def domestic_prices(
    service: Annotated[GoldPriceService, Depends(get_gold_price_service)],
) -> list[DomesticPriceResponse]:
    try:
        return await service.domestic()
    except (OSError, sqlite3.Error, ValidationError) as exc:
        raise HTTPException(503, "国内金价暂时无法读取") from exc


@router.get("/reminder/config")
async def reminder_config(
    service: Annotated[GoldPriceService, Depends(get_gold_price_service)],
) -> GoldAlertConfig:
    try:
        enabled = await service.alerts.client() is not None
    except (OSError, ValueError) as exc:
        raise HTTPException(503, "金价提醒配置暂时无法读取") from exc
    return GoldAlertConfig(
        template_id=service.alerts.settings.gold_reminder_template_id if enabled else None
    )


@router.post("/subscriptions", status_code=201)
async def subscribe(
    alert: GoldAlertRequest,
    service: Annotated[GoldPriceService, Depends(get_gold_price_service)],
) -> dict[str, bool]:
    try:
        await service.subscribe_alert(alert)
    except GoldAlertRegistrationError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    except (WechatApiError, httpx.HTTPError) as exc:
        raise HTTPException(502, "微信登录校验失败，请重新授权") from exc
    except (sqlite3.Error, OSError, ValueError) as exc:
        raise HTTPException(503, "提醒暂时无法保存，请稍后再试") from exc
    return {"subscribed": True}


@admin_router.get("/config", response_model=GoldPriceConfig)
async def get_config(
    service: Annotated[GoldPriceService, Depends(get_gold_price_service)],
) -> GoldPriceConfig:
    try:
        return await service.config()
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(503, "金价抓取配置暂时无法读取") from exc


@admin_router.put("/config", response_model=GoldPriceConfig)
async def set_config(
    config: GoldPriceConfig,
    service: Annotated[GoldPriceService, Depends(get_gold_price_service)],
) -> GoldPriceConfig:
    try:
        return await service.set_config(config)
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(503, "金价抓取配置暂时无法保存") from exc
