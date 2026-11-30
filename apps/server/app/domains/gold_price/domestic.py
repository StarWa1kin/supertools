import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser

import httpx
from pydantic import ValidationError

from app.domains.gold_price.schemas import DomesticQuote

SOURCE_URL = "https://www.huilvbiao.com/gold"
BEIJING = timezone(timedelta(hours=8))
BANK_PRODUCTS = {
    "tz_ruyi": "工商银行如意金条",
    "tz_ldjt": "建设银行龙鼎金条",
    "tz_nyjt": "农行传世之宝金条",
    "tz_zgjt": "中国银行金条",
    "tz_pfjt": "浦发银行投资金条",
}
GOLD_RECYCLING = {"黄金回收", "24K金回收", "18K金回收", "14K金回收"}
logger = logging.getLogger(__name__)


class QuoteTables(HTMLParser):
    """Read text cells, including prices inside links or strong elements."""

    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self.table: list[list[str]] | None = None
        self.row: list[str] | None = None
        self.cell: list[str] | None = None
        self.paragraph: list[str] | None = None
        self.date_text = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in {"th", "td"} and self.row is not None:
            self.cell = []
        elif tag == "p":
            self.paragraph = []

    def handle_data(self, data: str) -> None:
        if self.cell is not None:
            self.cell.append(data)
        if self.paragraph is not None:
            self.paragraph.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"th", "td"} and self.cell is not None and self.row is not None:
            self.row.append("".join(self.cell).strip())
            self.cell = None
        elif tag == "tr" and self.row is not None and self.table is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = None
        elif tag == "p" and self.paragraph is not None:
            match = re.fullmatch(
                r"\s*更新日期\s*[:：]\s*(\d{4}-\d{2}-\d{2})\s*", "".join(self.paragraph)
            )
            if match:
                self.date_text = match[1]
            self.paragraph = None


def parse_quotes(page: str, url: str, product: str | None = None) -> list[DomesticQuote]:
    parser = QuoteTables()
    parser.feed(page)
    parser.close()
    quotes = []
    today = datetime.now(BEIJING).date()
    for table in parser.tables:
        if not table:
            continue
        header = table[0]
        for cells in table[1:]:
            if len(cells) != len(header):
                continue
            if product and header == ["产品", "价格", "单位", "涨跌"] and cells[0] == product:
                category, name, price, unit, day = "bank", *cells[:3], parser.date_text
            elif not product and header == [
                "品牌",
                "黄金价",
                "铂金价",
                "金条价",
                "单位",
                "更新日期",
            ]:
                category, name, price, unit, day = "jewelry", *cells[:2], *cells[4:]
            elif (
                not product
                and header == ["品种", "价格", "单位", "日期"]
                and cells[0] in GOLD_RECYCLING
            ):
                category, name, price, unit, day = "recycling", *cells
            else:
                continue
            if unit != "元/克":
                continue
            try:
                quote = DomesticQuote.model_validate(
                    {
                        "category": category,
                        "name": name,
                        "price_per_gram": price,
                        "quote_date": day,
                        "source_url": url,
                    }
                )
            except ValidationError:
                continue
            if quote.quote_date <= today:
                quotes.append(quote)
    return quotes


async def fetch_domestic(client: httpx.AsyncClient) -> list[DomesticQuote]:
    limit = asyncio.Semaphore(3)

    async def fetch(url: str, product: str | None = None) -> list[DomesticQuote]:
        try:
            async with (
                limit,
                asyncio.timeout(8),
                client.stream(
                    "GET", url, headers={"Accept": "text/html"}, follow_redirects=False
                ) as response,
            ):
                response.raise_for_status()
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > 512 * 1024:
                        raise ValueError("quote page too large")
                rows = parse_quotes(body.decode("utf-8"), url, product)
                if not rows:
                    raise ValueError("no matching quote rows")
                return rows
        except (httpx.HTTPError, TimeoutError, ValueError) as exc:
            logger.warning("Gold market fetch failed url=%s type=%s", url, type(exc).__name__)
            return []

    results = await asyncio.gather(
        fetch(SOURCE_URL),
        *(fetch(f"{SOURCE_URL}/{path}", name) for path, name in BANK_PRODUCTS.items()),
    )
    return [quote for group in results for quote in group]
