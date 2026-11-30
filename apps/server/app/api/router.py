from fastapi import APIRouter

from app.admin.router import router as admin_router
from app.domains.codex_watch.router import router as codex_watch_router
from app.domains.gold_price.router import router as gold_price_router
from app.domains.oil_price.router import router as oil_price_router
from app.domains.video_parser.router import router as video_parser_router

api_router = APIRouter()
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(codex_watch_router, prefix="/codex-watch", tags=["codex-watch"])
api_router.include_router(gold_price_router, prefix="/gold-price", tags=["gold-price"])
api_router.include_router(oil_price_router, prefix="/oil-price", tags=["oil-price"])
api_router.include_router(video_parser_router, prefix="/video-parser", tags=["video-parser"])
