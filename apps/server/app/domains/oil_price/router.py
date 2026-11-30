import sqlite3

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError

from app.domains.oil_price.schemas import OilPriceSnapshot
from app.domains.oil_price.service import OilPriceService

router = APIRouter()


@router.get("/snapshot", response_model=OilPriceSnapshot)
def oil_price_snapshot(request: Request) -> OilPriceSnapshot:
    service: OilPriceService = request.app.state.oil_prices
    try:
        return service.snapshot()
    except (OSError, sqlite3.Error, ValidationError) as exc:
        raise HTTPException(503, "暂时无法读取油价，请稍后刷新") from exc
