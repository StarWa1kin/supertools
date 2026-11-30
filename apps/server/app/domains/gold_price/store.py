import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from app.domains.gold_price.schemas import DomesticQuote, GoldQuote


class GoldPriceStore:
    def __init__(self, directory: Path, default_interval: int) -> None:
        self.path = directory / "gold-price.sqlite3"
        self.default_interval = default_interval

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.row_factory = sqlite3.Row
            connection.execute("""
                CREATE TABLE IF NOT EXISTS gold_price (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    interval_override INTEGER,
                    last_attempt REAL,
                    last_attempt_failed INTEGER NOT NULL DEFAULT 0,
                    quote TEXT,
                    quoted_at REAL
                )
            """)
            yield connection

    @staticmethod
    def ensure_domestic_table(connection: sqlite3.Connection) -> None:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS domestic_gold (
                category TEXT NOT NULL, name TEXT NOT NULL, quote_date TEXT NOT NULL,
                payload TEXT NOT NULL, attempt REAL NOT NULL, fetched_at REAL NOT NULL,
                PRIMARY KEY (category, name)
            )
        """)

    def save_domestic(self, attempt: float, fetched_at: float, rows: list[DomesticQuote]) -> None:
        with self.connect() as connection:
            self.ensure_domestic_table(connection)
            connection.executemany(
                """
                INSERT INTO domestic_gold VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(category, name) DO UPDATE SET
                    quote_date=excluded.quote_date, payload=excluded.payload,
                    attempt=excluded.attempt, fetched_at=excluded.fetched_at
                WHERE excluded.quote_date >= domestic_gold.quote_date
                  AND excluded.attempt >= domestic_gold.attempt
                """,
                [
                    (
                        r.category,
                        r.name,
                        r.quote_date.isoformat(),
                        r.model_dump_json(),
                        attempt,
                        fetched_at,
                    )
                    for r in rows
                ],
            )

    def domestic_rows(self) -> list[sqlite3.Row]:
        with self.connect() as connection:
            self.ensure_domestic_table(connection)
            return connection.execute("""
                SELECT d.*, g.last_attempt FROM domestic_gold d CROSS JOIN gold_price g
                ORDER BY d.category, d.name
            """).fetchall()

    def read(self) -> sqlite3.Row | None:
        with self.connect() as connection:
            return connection.execute("SELECT * FROM gold_price WHERE id = 1").fetchone()

    def interval(self, row: sqlite3.Row | None) -> int:
        return (row["interval_override"] if row else None) or self.default_interval

    def set_interval(self, seconds: int) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO gold_price (id, interval_override) VALUES (1, ?)
                ON CONFLICT (id) DO UPDATE SET interval_override = excluded.interval_override
                """,
                (seconds,),
            )

    def claim_fetch(self, now: float) -> bool:
        # Claim the interval atomically so concurrent workers share one upstream fetch.
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO gold_price (id, last_attempt) VALUES (1, ?)
                ON CONFLICT (id) DO UPDATE SET last_attempt = excluded.last_attempt
                WHERE last_attempt IS NULL
                   OR last_attempt + COALESCE(interval_override, ?) <= excluded.last_attempt
                """,
                (now, self.default_interval),
            )
            return cursor.rowcount == 1

    def finish_fetch(self, attempt: float, quote: GoldQuote | None) -> None:
        with self.connect() as connection:
            if quote is not None:
                quoted_at = quote.quoted_at.timestamp()
                cursor = connection.execute(
                    """
                    UPDATE gold_price SET quote = ?, quoted_at = ?, last_attempt_failed = 0
                    WHERE id = 1 AND last_attempt = ? AND (quoted_at IS NULL OR quoted_at <= ?)
                    """,
                    (quote.model_dump_json(), quoted_at, attempt, quoted_at),
                )
                if cursor.rowcount:
                    return
            connection.execute(
                "UPDATE gold_price SET last_attempt_failed = 1 WHERE id = 1 AND last_attempt = ?",
                (attempt,),
            )
