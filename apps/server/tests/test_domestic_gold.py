import asyncio
from pathlib import Path

import httpx

from app.core.config import Settings
from app.domains.gold_price.domestic import BANK_PRODUCTS, SOURCE_URL, parse_quotes
from app.domains.gold_price.service import GoldPriceService

SUMMARY = (Path(__file__).parent / "fixtures/domestic_gold.html").read_text(encoding="utf-8")
BANK_HTML = """
<p><i></i>更新日期: 2026-11-30</p>
<table><tr><th>产品</th><th>价格</th><th>单位</th><th>涨跌</th></tr>
<tr><td>工商银行如意金条</td><td><strong>803.88</strong></td><td>元/克</td><td>--</td></tr></table>
"""


def test_filter_and_separate_market_prices() -> None:
    assert [
        (q.category, q.name, str(q.price_per_gram)) for q in parse_quotes(SUMMARY, SOURCE_URL)
    ] == [
        ("jewelry", "周大福", "1103"),
        ("jewelry", "周六福", "1098"),
        ("recycling", "24K金回收", "771"),
    ]
    for invalid in (BANK_HTML.replace("元/克", "元/件"), BANK_HTML.replace("2026-11-30", "")):
        assert not parse_quotes(invalid, SOURCE_URL, BANK_PRODUCTS["tz_ruyi"])


def test_bank_outage_keeps_last_dated_quote(tmp_path: Path) -> None:
    service = GoldPriceService(Settings.model_construct(gold_price_data_dir=tmp_path))
    bank_online = True

    def serve(request: httpx.Request) -> httpx.Response:
        if str(request.url) == SOURCE_URL:
            return httpx.Response(200, text=SUMMARY)
        if bank_online and request.url.path.endswith("/tz_ruyi"):
            return httpx.Response(200, text=BANK_HTML)
        return httpx.Response(503)

    async def run() -> None:
        nonlocal bank_online
        async with httpx.AsyncClient(transport=httpx.MockTransport(serve)) as client:
            assert service.store.claim_fetch(1000)
            await service.collect_domestic(client, 1000)
            rows = await service.domestic()
            assert len(rows) == 4
            bank = next(row for row in rows if row.category == "bank")
            assert str(bank.price_per_gram) == "803.88"
            assert bank.source_url.endswith("/tz_ruyi")
            bank_online = False
            assert service.store.claim_fetch(1300)
            await service.collect_domestic(client, 1300)
            cached = next(row for row in await service.domestic() if row.category == "bank")
            assert cached.stale and cached.fetched_at == bank.fetched_at

    asyncio.run(run())
