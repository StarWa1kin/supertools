import asyncio
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.domains.oil_price.calendar import estimate_next_window
from app.domains.oil_price.market import MARKET_ENDPOINT, MARKET_INTERVAL, fetch_market_prices
from app.domains.oil_price.router import router
from app.domains.oil_price.schemas import CHINA_TIME
from app.domains.oil_price.service import OilPriceService
from app.domains.oil_price.source import (
    LOCAL_FEEDS,
    NATIONAL_FEED,
    article_links,
    collect_feed,
    fetch_html,
    parse_local,
)

BEIJING_PATH = "/fgwzwgk/2024zcwj/bwqtwj/202611/t20261126_4958701.htm"
SHANGHAI_PATH = "/nw12344/20261126/f64d548031024a60872baa91bc42bdbe.html"
SICHUAN_PATH = "/sfgw/tzgg/2026/11/26/notice.shtml"
NATIONAL_PATH = "/xwdt/xwfb/202611/t20261126_1409082.html"
FIXTURES = Path(__file__).with_name("fixtures")


def clock(day: int, hour: int = 0) -> datetime:
    return datetime(2026, 11, day, hour, tzinfo=CHINA_TIME)


def oil_service(tmp_path: Path) -> OilPriceService:
    return OilPriceService(Settings(OIL_PRICE_DATA_DIR=tmp_path, OIL_PRICE_SYNC_ENABLED=False))


def test_beijing_and_shanghai_parse_only_official_per_liter_columns() -> None:
    for name, path, price, column in (
        ("beijing", BEIJING_PATH, 802, -1),
        ("shanghai", SHANGHAI_PATH, 798, None),
    ):
        html = (FIXTURES / f"oil_{name}.html").read_text(encoding="utf-8")
        notice = parse_local(date(2026, 11, 26), path, html, column)
        assert notice.prices["92"] == price
        assert notice.effective_at == clock(27)
        with pytest.raises(ValueError, match="per-liter prices"):
            parse_local(date(2026, 11, 26), path, html.replace("元/升", "元/吨"), column)


def test_regional_prices_roll_over_at_china_midnight_and_keep_cached_data(tmp_path: Path) -> None:
    service = oil_service(tmp_path)

    before = service.snapshot(clock(26, 23))
    region = before.regions[0]
    assert region.current is not None and region.current.prices[0].cents_per_liter == 837
    assert region.pending is not None and region.pending.prices[0].cents_per_liter == 802

    after = service.snapshot(clock(27))
    region = after.regions[0]
    assert region.pending is None
    assert region.current is not None and region.current.prices[0].change_cents_per_liter == -35
    assert region.stale
    assert after.next_window == date(2026, 12, 10)
    assert [notice.outcome for notice in after.history] == ["down", "down", "up", "unchanged"]


def test_window_uses_makeup_workdays_and_expires() -> None:
    announced_on = date(2026, 9, 24)
    window = date(2026, 10, 15)
    assert estimate_next_window(announced_on, window) == window
    assert estimate_next_window(announced_on, window + timedelta(days=1)) is None
    assert estimate_next_window(date(2027, 12, 31), date(2027, 12, 31)) is None


def test_collects_sources_independently_and_persists_prices(tmp_path: Path) -> None:
    paths = dict(
        zip((feed.url for feed in LOCAL_FEEDS[:2]), (BEIJING_PATH, SHANGHAI_PATH), strict=True)
    )
    pages = {
        BEIJING_PATH: (FIXTURES / "oil_beijing.html")
        .read_text(encoding="utf-8")
        .replace("8.02", "8.03"),
        SHANGHAI_PATH: (FIXTURES / "oil_shanghai.html").read_text(encoding="utf-8"),
        NATIONAL_PATH: (
            "<p>自11月26日24时起，每吨分别应上调600元、550元，实际上调500元、450元。</p>"
        ),
    }
    fail_beijing = False

    def respond(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == NATIONAL_FEED.url:
            return httpx.Response(
                200, text=f'<a href="{NATIONAL_PATH}">2026年11月26日国内成品油价格调整</a>'
            )
        if url in paths:
            feed = next(feed for feed in LOCAL_FEEDS if feed.url == url)
            return httpx.Response(200, text=f'<a href="{paths[url]}">{feed.title}</a>')
        if fail_beijing and request.url.path == BEIJING_PATH:
            return httpx.Response(500)
        if request.url.path in pages:
            return httpx.Response(200, text=pages[request.url.path])
        return httpx.Response(404)

    async def sync() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            await oil_service(tmp_path).sync(client)

    asyncio.run(sync())
    before = oil_service(tmp_path).snapshot(clock(27))
    assert before.regions[0].checked_at
    assert before.regions[0].current is not None
    assert before.regions[0].current.prices[0].cents_per_liter == 803
    assert before.history[0].gasoline_yuan_per_ton == 500

    fail_beijing = True
    asyncio.run(sync())
    after = oil_service(tmp_path).snapshot(clock(27))
    assert after.regions[0].current == before.regions[0].current
    assert after.regions[0].checked_at == before.regions[0].checked_at
    assert after.regions[0].stale
    assert not after.regions[1].stale


def test_fetch_rejects_official_source_redirect_to_another_origin() -> None:
    requests: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        return httpx.Response(302, headers={"location": "http://127.0.0.1/invalid"})

    async def fetch() -> None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(respond), follow_redirects=True
        ) as client:
            with pytest.raises(ValueError, match="source host"):
                await fetch_html(client, NATIONAL_FEED.url, NATIONAL_FEED.url)

    asyncio.run(fetch())
    assert requests == [NATIONAL_FEED.url]


def test_public_snapshot_returns_pricing_and_announcement_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = oil_service(tmp_path)
    snapshot = service.snapshot(clock(27))
    monkeypatch.setattr(service, "snapshot", lambda: snapshot)
    app = FastAPI()
    app.state.oil_prices = service
    app.include_router(router, prefix="/api/v1/oil-price")
    response = TestClient(app).get("/api/v1/oil-price/snapshot")

    assert response.status_code == 200
    body = response.json()
    cities = {city: region for region in body["regions"] for city in region["cities"]}
    assert set(cities) == {
        "北京市",
        "上海市",
        "广州市",
        "深圳市",
        "成都市",
        "杭州市",
        "重庆市",
        "武汉市",
        "南京市",
        "苏州市",
    }
    assert cities["广州市"] == cities["深圳市"]
    assert cities["南京市"] == cities["苏州市"]
    assert cities["成都市"]["price_zone"] == "四川一价区"
    chengdu_92 = cities["成都市"]["current"]["prices"][0]
    assert chengdu_92 == {"grade": "92", "cents_per_liter": 811, "change_cents_per_liter": -35}
    assert all(
        {p["grade"] for p in region["current"]["prices"]} >= {"92", "95", "0"}
        for region in cities.values()
    )
    assert body["regions"][0]["current"]["effective_at"] == "2026-11-27T00:00:00+08:00"
    assert body["history"][0]["source_url"].endswith(NATIONAL_PATH)


def test_listing_extracts_province_links_from_titles_and_cdata() -> None:
    guangdong = next(feed for feed in LOCAL_FEEDS if feed.region and feed.region.id == "guangdong")
    jiangsu = next(feed for feed in LOCAL_FEEDS if feed.region and feed.region.id == "jiangsu")

    latest = date(2026, 11, 26)
    gd_links = article_links(
        guangdong,
        '<a href="/ywgg/content/new.html">2026年11月26日24时起成品油价格调整</a>'
        '<a href="/ywgg/content/duplicate.html">2026年11月26日24时起成品油价格调整</a>'
        '<a href="/ywgg/content/old.html">2026年11月12日24时起成品油价格调整</a>'
        '<a href="/ywgg/content/no.html">2026年12月10日成品油价格不作调整</a>',
    )
    assert gd_links[0][0] == latest
    assert len(gd_links) == 2
    js_links = article_links(
        jiangsu,
        '<script type="text/xml"><record><![CDATA['
        '<a href="/art/2026/11/26/art_1.html">江苏省成品油价格调整公告</a>'
        "]]></record></script>",
    )
    assert js_links == [(latest, "https://fzggw.jiangsu.gov.cn/art/2026/11/26/art_1.html")]


def test_provincial_price_table_uses_retail_per_liter() -> None:
    html = """
      <p>自202 6年11月26日24时起执行。</p>
      <table>
        <tr><td>项目</td><td>最高零售价格</td><td>最高批发价格</td></tr>
        <tr><td>吨价</td><td>升价</td><td>吨价</td></tr>
        <tr><td>92#国VIB汽油</td><td>10605</td><td>7.99</td><td>10305</td></tr>
        <tr><td>95#国VIB汽油</td><td>11206</td><td>8.49</td><td>10906</td></tr>
        <tr><td>0#国VI柴油</td><td>8945</td><td>7.65</td><td>8645</td></tr>
      </table>
    """
    assert parse_local(None, "/article", html, -2).prices == {"92": 799, "95": 849, "0": 765}


def test_sichuan_notice_reads_only_chengdus_price_zone() -> None:
    rows = [
        ["品名", "一价区", "二价区", "三价区"],
        ["", "最高批发价格", "最高零售价格"] * 3,
        [""] + ["元/吨", "元/吨", "元/升"] * 3,
        ["92﹟汽油（国Ⅵ）", "1", "1", "8.11", "1", "1", "8.19", "1", "1", "8.26"],
        ["95﹟汽油（国Ⅵ）", "1", "1", "8.67", "1", "1", "8.74", "1", "1", "8.82"],
        ["0﹟车用柴油（国Ⅵ）", "1", "1", "7.73", "1", "1", "7.82", "1", "1", "7.90"],
    ]
    word_rows = [
        "<w:tr>"
        + "".join(f"<w:tc><w:p><w:r><w:t>{escape(cell)}</w:t></w:r></w:p></w:tc>" for cell in row)
        + "</w:tr>"
        for row in rows
    ]
    document = BytesIO()
    with ZipFile(document, "w") as archive:
        archive.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body><w:tbl>" + "".join(word_rows) + "</w:tbl></w:body></w:document>",
        )

    feed = next(feed for feed in LOCAL_FEEDS if feed.region and feed.region.id == "sichuan-first")

    def respond(request: httpx.Request) -> httpx.Response:
        if str(request.url) == feed.url:
            return httpx.Response(200, text=f'<a href="{SICHUAN_PATH}">{feed.title}</a>')
        if request.url.path == SICHUAN_PATH:
            return httpx.Response(
                200,
                text='自2026年11月26日24时起执行。<a href="./table.docx">最高批发零售价格表</a>',
            )
        assert request.url.path.endswith("/table.docx")
        return httpx.Response(200, content=document.getvalue())

    async def fetch() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            notice = (await collect_feed(client, feed, set()))[0]
            assert notice.model_dump()["prices"] == {"92": 811, "95": 867, "0": 773}

    asyncio.run(fetch())


def test_wuhan_repost_uses_announced_price_date_instead_of_article_date() -> None:
    feed = next(feed for feed in LOCAL_FEEDS if feed.region and feed.region.id == "hubei")
    title = (
        "湖北油价定了：11月26日24时起，92号汽油每升8.03元，95号汽油每升8.59元，0号柴油每升7.68元"
    )

    def respond(request: httpx.Request) -> httpx.Response:
        if str(request.url) == feed.url:
            return httpx.Response(200, text=f'<a href="/202611/t20261127_1.shtml">{title}</a>')
        return httpx.Response(200, text=f"<title>{title}</title><p>自2026年11月26日24时起</p>")

    async def fetch() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            notice = (await collect_feed(client, feed, set()))[0]
            assert notice.announced_on == date(2026, 11, 26)
            assert notice.effective_at == clock(27)
            assert notice.model_dump()["prices"] == {"92": 803, "95": 859, "0": 768}

    asyncio.run(fetch())


def test_market_98_is_validated_per_city_and_expires(tmp_path: Path) -> None:
    service = oil_service(tmp_path)
    now = clock(27, 2)
    assert service.store.reserve_market_fetch(now)
    document = {
        "北京": {"92": 8.02, "95": 8.54, "98": 10.04, "0": 7.74},
        "上海": {"92": 8.33, "95": 8.87, "98": 10.49, "0": 8.03},
        "广东": {"92": 8.04, "95": 8.71, "98": 10.71, "0": 7.69},
        "深圳": {"92": 8.04, "95": 8.71, "98": 10.69, "0": 7.69},
        "四川": {"92": 8.19, "95": 8.74, "98": 9.97, "0": 7.82},
        "浙江": {"92": 7.99, "95": 8.49, "98": 0, "0": 7.67},
    }

    def respond(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == MARKET_ENDPOINT
        return httpx.Response(200, json={"code": 0, "data": {"prices": document}})

    async def store_book() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            book = await fetch_market_prices(client, now)
        service.store.save_market(book)

    asyncio.run(store_book())
    regions = {region.id: region for region in service.snapshot(now).regions}
    beijing = regions["beijing"]
    assert beijing.current and all(price.grade != "98" for price in beijing.current.prices)
    assert beijing.market_98_by_city["北京市"].cents_per_liter == 1004
    assert beijing.market_98_by_city["北京市"].fetched_at == now
    assert regions["guangdong"].market_98_by_city["广州市"].cents_per_liter == 1071
    assert regions["guangdong"].market_98_by_city["深圳市"].cents_per_liter == 1069
    assert regions["shanghai"].market_98_by_city == {}
    assert regions["sichuan-first"].market_98_by_city == {}
    assert regions["zhejiang"].market_98_by_city == {}
    expired = service.snapshot(now + timedelta(hours=24, seconds=1))
    assert all(not region.market_98_by_city for region in expired.regions)
    assert all(region.current for region in expired.regions)


def test_market_refresh_is_rate_limited_across_restarts_and_preserves_cache(tmp_path: Path) -> None:
    now = clock(27)
    reservation_dir = tmp_path / "reservation"
    assert oil_service(reservation_dir).store.reserve_market_fetch(now)
    assert not oil_service(reservation_dir).store.reserve_market_fetch(now + timedelta(hours=1))
    assert oil_service(reservation_dir).store.reserve_market_fetch(now + MARKET_INTERVAL)

    service = oil_service(tmp_path)
    requests = 0

    def respond(request: httpx.Request) -> httpx.Response:
        nonlocal requests
        assert str(request.url) == MARKET_ENDPOINT
        requests += 1
        if requests > 1:
            return httpx.Response(429)
        return httpx.Response(
            200,
            json={
                "code": 0,
                "data": {"prices": {"北京": {"92": 8.02, "95": 8.54, "98": 10.04, "0": 7.74}}},
            },
        )

    async def sync() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            await service.sync_market(client)
            await oil_service(tmp_path).sync_market(client)
            assert requests == 1
            _, _, stored = service.store.read()
            assert stored is not None
            with service.store.connect() as connection:
                connection.execute(
                    "UPDATE oil_market SET attempted_at=? WHERE id=1",
                    ((stored.fetched_at - MARKET_INTERVAL).isoformat(),),
                )
            await oil_service(tmp_path).sync_market(client)
            assert requests == 2
            assert service.store.read()[2] == stored

    asyncio.run(sync())
