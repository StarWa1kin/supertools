import asyncio
import logging
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser
from io import BytesIO
from typing import Literal
from unicodedata import normalize
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

import httpx

from app.domains.oil_price.schemas import (
    FUEL_GRADES,
    FuelGrade,
    LocalNotice,
    NationalNotice,
    Notice,
    Region,
    effective_at_midnight,
)

MAX_RESPONSE_BYTES = 2 * 1024 * 1024
logger = logging.getLogger(__name__)
HTML_WHITESPACE = re.compile(r"\s+")
ARTICLE_DAY = re.compile(r"(?:/t|/)(20\d{2})(\d{2})(\d{2})(?:_|/)")
SLASH_DAY = re.compile(r"/(20\d{2})/(\d{1,2})/(\d{1,2})/")
CHINESE_DAY = r"(20\d{2})年(\d{1,2})月(\d{1,2})日"
RECORD_HTML = re.compile(r"<record>\s*<!\[CDATA\[(.*?)\]\]>\s*</record>", re.S)
GRADE_LABEL = re.compile(
    r"(-?\d+)(?:号|#)(?:(?:国VI(?:B)?)?(?:车用)?(?:汽油|柴油))?(?:\((?:国)?VI(?:B)?\))?"
)
PRICE_PER_LITER = re.compile(r"\d{1,2}\.\d{2}")
HEADLINE_PRICE = re.compile(r"(92|95|0)号(?:汽油|柴油)每升(\d{1,2}\.\d{2})元")
WORD_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


@dataclass(frozen=True)
class OfficialFeed:
    url: str
    title: str
    region: Region | None = None
    price_column: int | None = None
    local_format: Literal["table", "sichuan_docx", "headline"] = "table"


NATIONAL_FEED = OfficialFeed("https://www.ndrc.gov.cn/xwdt/xwfb/index.html", "成品油价格")
LOCAL_FEEDS = (
    OfficialFeed(
        "https://fgw.beijing.gov.cn/fgwzwgk/2024zcwj/bwqtwj/",
        "本市成品油价格调整",
        Region(id="beijing", province="北京", cities=("北京市",), source_name="北京市发改委"),
        price_column=-1,
    ),
    OfficialFeed(
        "https://www.shanghai.gov.cn/nw12344/",
        "关于车用汽、柴油价格的通知",
        Region(id="shanghai", province="上海", cities=("上海市",), source_name="上海市发改委"),
    ),
    OfficialFeed(
        "https://drc.gd.gov.cn/ywgg/",
        "成品油价格调整",
        Region(
            id="guangdong",
            province="广东",
            cities=("广州市", "深圳市"),
            source_name="广东省发改委",
        ),
        price_column=-1,
    ),
    OfficialFeed(
        "https://fgw.sc.gov.cn/sfgw/tzgg/olist.shtml",
        "成品油价格的通知",
        Region(
            id="sichuan-first",
            province="四川",
            cities=("成都市",),
            price_zone="四川一价区",
            source_name="四川省发改委",
        ),
        local_format="sichuan_docx",
    ),
    OfficialFeed(
        "https://fzggw.zj.gov.cn/",
        "浙江省成品油价格调整",
        Region(id="zhejiang", province="浙江", cities=("杭州市",), source_name="浙江省发改委"),
        price_column=-2,
    ),
    OfficialFeed(
        "https://fzggw.cq.gov.cn/zwgk/zfxxgkml/jgxx/jgzc/index.html",
        "重庆市成品油价格调整",
        Region(id="chongqing", province="重庆", cities=("重庆市",), source_name="重庆市发改委"),
        price_column=-3,
    ),
    OfficialFeed(
        "https://www.wuhan.gov.cn/",
        "湖北油价",
        Region(
            id="hubei",
            province="湖北",
            cities=("武汉市",),
            source_name="武汉市政府网",
        ),
        local_format="headline",
    ),
    OfficialFeed(
        "https://fzggw.jiangsu.gov.cn/col/col284/index.html",
        "江苏省成品油价格调整公告",
        Region(
            id="jiangsu", province="江苏", cities=("南京市", "苏州市"), source_name="江苏省发改委"
        ),
        price_column=-2,
    ),
)


@dataclass
class Table:
    rows: list[list[str]] = field(default_factory=list)
    row: list[str] | None = None
    cell: list[str] | None = None


class OfficialHtml(HTMLParser):
    def __init__(self, html: str) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self.tables: list[list[list[str]]] = []
        self.text: list[str] = []
        self.title: list[str] = []
        self.in_title = False
        self.link: str | None = None
        self.link_text: list[str] = []
        self.open_tables: list[Table] = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            self.link = dict(attrs).get("href")
            self.link_text = [dict(attrs).get("title") or ""]
        elif tag == "title":
            self.in_title = True
        elif tag == "table":
            self.open_tables.append(Table())
        elif self.open_tables:
            table = self.open_tables[-1]
            if tag == "tr":
                table.row = []
            elif tag in ("td", "th"):
                table.cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self.link is not None:
            self.links.append((self.link, "".join(self.link_text)))
            self.link = None
        elif tag == "title":
            self.in_title = False
        elif self.open_tables:
            table = self.open_tables[-1]
            if tag in ("td", "th") and table.row is not None and table.cell is not None:
                table.row.append(HTML_WHITESPACE.sub("", "".join(table.cell)))
                table.cell = None
            elif tag == "tr" and table.row:
                table.rows.append(table.row)
                table.row = None
            elif tag == "table":
                self.tables.append(self.open_tables.pop().rows)

    def handle_data(self, data: str) -> None:
        self.text.append(data)
        if self.in_title:
            self.title.append(data)
        if self.link is not None:
            self.link_text.append(data)
        if self.open_tables and self.open_tables[-1].cell is not None:
            self.open_tables[-1].cell.append(data)


def same_origin(base: str, target: str) -> bool:
    official = urlsplit(base)
    candidate = urlsplit(target)
    return candidate.scheme == "https" and candidate.netloc.lower() == official.netloc.lower()


def parse_day(match: re.Match[str]) -> date:
    return date(*(int(part) for part in match.groups()))


def article_links(feed: OfficialFeed, html: str) -> list[tuple[date | None, str]]:
    page = OfficialHtml(html)
    for record in RECORD_HTML.findall(html):
        page.links.extend(OfficialHtml(record).links)
    found: dict[str, date | None] = {}
    seen_days: set[date] = set()
    for href, label in page.links:
        title = HTML_WHITESPACE.sub("", label)
        if feed.title not in title or (feed.region and "不作调整" in title):
            continue
        if feed.local_format == "headline" and len(set(HEADLINE_PRICE.findall(title))) != 3:
            continue
        if feed.region is None and not re.search(CHINESE_DAY + r".*(?:调整|调控)", title):
            continue
        url = urljoin(feed.url, href)
        path = urlsplit(url).path
        if not same_origin(feed.url, url) or not path.endswith((".htm", ".html", ".shtml")):
            continue
        match = re.search(CHINESE_DAY, title) or ARTICLE_DAY.search(path) or SLASH_DAY.search(path)
        try:
            day = parse_day(match) if match else None
        except ValueError:
            continue
        if day is None and feed.region is None:
            continue
        if day is None and url == feed.url:
            continue
        if day is not None:
            if day in seen_days:
                continue
            seen_days.add(day)
        found.setdefault(urlsplit(url)._replace(query="", fragment="").geturl(), day)
    links = [(day, url) for url, day in found.items()]
    if all(day is not None for day, _ in links):
        links.sort(key=lambda item: item[0] or date.min, reverse=True)
    return links[:6]


def prices_in_table(rows: list[list[str]], price_column: int | None) -> dict[FuelGrade, int]:
    rows = [[normalize("NFKC", cell) for cell in row] for row in rows]
    headers = {cell for row in rows[:3] for cell in row}
    if not headers.intersection({"元/升", "升价", "零售价(元/升)"}):
        return {}
    if not headers.intersection({"最高零售价", "最高零售价格", "最高销售价格", "零售价"}):
        return {}

    prices: dict[FuelGrade, int] = {}
    active_grade: FuelGrade | None = None
    for row in rows:
        match = next((match for label in row[:2] if (match := GRADE_LABEL.fullmatch(label))), None)
        if match:
            active_grade = next((grade for grade in FUEL_GRADES if grade == match[1]), None)
        if price_column is None:
            # Shanghai uses a second row with a rowspan and an explicit per-liter unit.
            value = row[-1] if "元/升" in row and len(row) in (2, 3) else ""
        else:
            value = row[price_column] if match and len(row) >= abs(price_column) + 1 else ""
        if active_grade is not None and PRICE_PER_LITER.fullmatch(value):
            amount = int(Decimal(value) * 100)
            if active_grade in prices and prices[active_grade] != amount:
                raise ValueError("Multiple prices for one fuel grade")
            prices[active_grade] = amount
            active_grade = None
    return prices


def local_adjustment_day(page: OfficialHtml, listed_day: date | None) -> date:
    body = HTML_WHITESPACE.sub("", normalize("NFKC", "".join(page.text)))
    days = {parse_day(match) for match in re.finditer(CHINESE_DAY + "24时", body)}
    if listed_day in days:
        assert listed_day is not None
        return listed_day
    if len(days) == 1:
        return days.pop()
    raise ValueError("Missing or ambiguous local effective date")


def parse_local(
    listed_day: date | None, url: str, html: str, price_column: int | None
) -> LocalNotice:
    page = OfficialHtml(html)
    announced_on = local_adjustment_day(page, listed_day)
    for table in page.tables:
        prices = prices_in_table(table, price_column)
        if {"92", "95", "0"} <= prices.keys():
            return LocalNotice(
                announced_on=announced_on,
                effective_at=effective_at_midnight(announced_on),
                source_url=url,
                prices=prices,
            )
    raise ValueError("Missing local per-liter prices")


def parse_sichuan_docx(data: bytes) -> dict[FuelGrade, int]:
    try:
        with ZipFile(BytesIO(data)) as archive:
            entry = archive.getinfo("word/document.xml")
            if entry.file_size > MAX_RESPONSE_BYTES:
                raise ValueError("Sichuan price table XML too large")
            document = archive.read(entry)
        if b"<!DOCTYPE" in document:
            raise ValueError("Unexpected declaration in Sichuan price table")
        root = ElementTree.fromstring(document)
    except (BadZipFile, KeyError, ElementTree.ParseError, RuntimeError) as exc:
        raise ValueError("Invalid Sichuan price document") from exc

    for table in root.findall(".//w:tbl", WORD_NS):
        rows = [
            [
                HTML_WHITESPACE.sub(
                    "", "".join(node.text or "" for node in cell.findall(".//w:t", WORD_NS))
                )
                for cell in row.findall("w:tc", WORD_NS)
            ]
            for row in table.findall("w:tr", WORD_NS)
        ]
        if len(rows) < 3 or rows[0] != ["品名", "一价区", "二价区", "三价区"]:
            continue
        if rows[2] != ["", "元/吨", "元/吨", "元/升"] + ["元/吨", "元/吨", "元/升"] * 2:
            continue
        prices = prices_in_table(rows, -7)
        if {"92", "95", "0"} <= prices.keys():
            return prices
    raise ValueError("Missing Sichuan first-zone per-liter prices")


async def parse_regional_notice(
    client: httpx.AsyncClient, feed: OfficialFeed, listed_day: date | None, url: str, html: str
) -> LocalNotice:
    if feed.local_format == "table":
        return parse_local(listed_day, url, html, feed.price_column)
    page = OfficialHtml(html)
    announced_on = local_adjustment_day(page, listed_day)
    prices: dict[FuelGrade, int] = {}
    if feed.local_format == "sichuan_docx":
        attachments = [
            urljoin(url, href)
            for href, label in page.links
            if "最高批发零售价格表" in label and urlsplit(href).path.endswith(".docx")
        ]
        if len(attachments) != 1:
            raise ValueError("Missing Sichuan price table attachment")
        data, _ = await fetch_source(client, feed.url, attachments[0])
        prices = parse_sichuan_docx(data)
    else:
        headline = HTML_WHITESPACE.sub("", "".join(page.title))
        amounts = dict(HEADLINE_PRICE.findall(headline))
        prices = {
            grade: int(Decimal(amounts[grade]) * 100) for grade in FUEL_GRADES if grade in amounts
        }
    if not {"92", "95", "0"} <= prices.keys():
        raise ValueError("Missing local per-liter prices")
    return LocalNotice(
        announced_on=announced_on,
        effective_at=effective_at_midnight(announced_on),
        source_url=url,
        prices=prices,
    )


def parse_national(announced_on: date, url: str, html: str) -> NationalNotice:
    body = HTML_WHITESPACE.sub("", "".join(OfficialHtml(html).text))
    actual = re.search(r"实际([上下])调(\d+)元[、，和](\d+)元", body)
    regular = re.search(r"每吨分别([上下])调(\d+)元[、，和](\d+)元", body)
    if match := actual or regular:
        if f"{announced_on.month}月{announced_on.day}日24时" not in body:
            raise ValueError("Missing national effective date")
        direction, gasoline, diesel = match.groups()
        sign = 1 if direction == "上" else -1
    elif re.search(r"(?:汽[、，]柴油|成品油)价格不作调整", body):
        gasoline = diesel = "0"
        sign = 0
    else:
        raise ValueError("Missing national adjustment")
    return NationalNotice(
        announced_on=announced_on,
        effective_at=effective_at_midnight(announced_on),
        source_url=url,
        outcome="up" if sign > 0 else "down" if sign < 0 else "unchanged",
        gasoline_yuan_per_ton=sign * int(gasoline),
        diesel_yuan_per_ton=sign * int(diesel),
    )


async def fetch_once(client: httpx.AsyncClient, official_url: str, url: str) -> tuple[bytes, str]:
    async with asyncio.timeout(15):
        for _ in range(3):
            if not same_origin(official_url, url):
                raise ValueError("Unexpected oil price source host")
            async with client.stream("GET", url, follow_redirects=False) as response:
                if response.is_redirect and "location" in response.headers:
                    url = urljoin(url, response.headers["location"])
                    continue
                response.raise_for_status()
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_RESPONSE_BYTES:
                        raise ValueError("Oil price source response too large")
                return bytes(body), response.encoding or "utf-8"
    raise ValueError("Too many oil price source redirects")


async def fetch_source(client: httpx.AsyncClient, official_url: str, url: str) -> tuple[bytes, str]:
    try:
        return await fetch_once(client, official_url, url)
    except (httpx.ConnectError, httpx.TimeoutException, TimeoutError):
        return await fetch_once(client, official_url, url)


async def fetch_html(client: httpx.AsyncClient, official_url: str, url: str) -> str:
    data, encoding = await fetch_source(client, official_url, url)
    return data.decode(encoding, errors="replace")


async def collect_feed(
    client: httpx.AsyncClient, feed: OfficialFeed, known: set[str]
) -> list[Notice]:
    links = article_links(feed, await fetch_html(client, feed.url, feed.url))
    if not links:
        raise ValueError("No oil price announcements found")
    notices: list[Notice] = []
    for index, (announced_on, url) in enumerate(links):
        if index and url in known:
            continue
        try:
            html = await fetch_html(client, feed.url, url)
            if feed.region:
                notice = await parse_regional_notice(client, feed, announced_on, url, html)
            else:
                assert announced_on is not None
                notice = parse_national(announced_on, url, html)
            notices.append(notice)
        except (httpx.HTTPError, TimeoutError, ValueError):
            if index == 0:
                raise
            logger.warning(
                "Could not read oil price history for %s on %s", feed.title, announced_on
            )
    return notices
