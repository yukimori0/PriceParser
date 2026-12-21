from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal

_SCHEMA = """
CREATE TABLE IF NOT EXISTS "Rates" (
    "Id" INTEGER NOT NULL CONSTRAINT "PK_Rates" PRIMARY KEY AUTOINCREMENT,
    "Code" TEXT NOT NULL,
    "Name" TEXT NOT NULL,
    "Nominal" INTEGER NOT NULL,
    "Value" TEXT NOT NULL,
    "UnitRate" TEXT NOT NULL,
    "Date" TEXT NOT NULL,
    "FetchedAtUtc" TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS "IX_Rates_Code_Date" ON "Rates" ("Code", "Date");
CREATE INDEX IF NOT EXISTS "IX_Rates_Date" ON "Rates" ("Date");
"""

_COLUMNS = '"Id", "Code", "Name", "Nominal", "Value", "UnitRate", "Date", "FetchedAtUtc"'


@dataclass
class CurrencyRate:
    id: int | None
    code: str
    name: str
    nominal: int
    value: Decimal
    unit_rate: Decimal
    date: date
    fetched_at_utc: datetime


def format_decimal(value: Decimal) -> str:
    text = format(value.normalize(), "f")
    return "0" if text in ("-0", "") else text


def format_timestamp(value: datetime) -> str:
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.strftime("%Y-%m-%d %H:%M:%S.%f")


def parse_timestamp(text: str) -> datetime:
    main, _, fraction = text.replace("T", " ").rstrip("Z").partition(".")
    result = datetime.strptime(main, "%Y-%m-%d %H:%M:%S")
    if fraction:
        result = result.replace(microsecond=int(fraction[:6].ljust(6, "0")))
    return result.replace(tzinfo=timezone.utc)


def _row_to_rate(row: sqlite3.Row) -> CurrencyRate:
    return CurrencyRate(
        id=row["Id"],
        code=row["Code"],
        name=row["Name"],
        nominal=row["Nominal"],
        value=Decimal(str(row["Value"])),
        unit_rate=Decimal(str(row["UnitRate"])),
        date=date.fromisoformat(row["Date"]),
        fetched_at_utc=parse_timestamp(row["FetchedAtUtc"]),
    )


class Database:
    def __init__(self, path: str) -> None:
        self.path = path

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def ensure_created(self) -> None:
        with self.connect() as conn:
            conn.executescript(_SCHEMA)

    def latest_date(self) -> date | None:
        with self.connect() as conn:
            value = conn.execute('SELECT MAX("Date") FROM "Rates"').fetchone()[0]
        return None if value is None else date.fromisoformat(value)

    def rates_on(self, rates_date: date) -> list[CurrencyRate]:
        with self.connect() as conn:
            rows = conn.execute(
                f'SELECT {_COLUMNS} FROM "Rates" WHERE "Date" = ? ORDER BY "Code"',
                (rates_date.isoformat(),),
            ).fetchall()
        return [_row_to_rate(r) for r in rows]

    def latest_rate(self, code: str) -> CurrencyRate | None:
        with self.connect() as conn:
            row = conn.execute(
                f'SELECT {_COLUMNS} FROM "Rates" WHERE "Code" = ? ORDER BY "Date" DESC LIMIT 1',
                (code,),
            ).fetchone()
        return None if row is None else _row_to_rate(row)

    def history(self, code: str, start: date, end: date) -> list[CurrencyRate]:
        with self.connect() as conn:
            rows = conn.execute(
                f'SELECT {_COLUMNS} FROM "Rates" '
                'WHERE "Code" = ? AND "Date" >= ? AND "Date" <= ? ORDER BY "Date"',
                (code, start.isoformat(), end.isoformat()),
            ).fetchall()
        return [_row_to_rate(r) for r in rows]

    def existing_codes(self, conn: sqlite3.Connection, rates_date: date) -> set[str]:
        rows = conn.execute('SELECT "Code" FROM "Rates" WHERE "Date" = ?', (rates_date.isoformat(),))
        return {row["Code"] for row in rows}

    def insert(self, conn: sqlite3.Connection, rate: CurrencyRate) -> None:
        conn.execute(
            'INSERT INTO "Rates" ("Code", "Name", "Nominal", "Value", "UnitRate", "Date", "FetchedAtUtc") '
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                rate.code,
                rate.name,
                rate.nominal,
                format_decimal(rate.value),
                format_decimal(rate.unit_rate),
                rate.date.isoformat(),
                format_timestamp(rate.fetched_at_utc),
            ),
        )

    def update(self, conn: sqlite3.Connection, rate: CurrencyRate) -> None:
        conn.execute(
            'UPDATE "Rates" SET "Name" = ?, "Nominal" = ?, "Value" = ?, "UnitRate" = ?, "FetchedAtUtc" = ? '
            'WHERE "Code" = ? AND "Date" = ?',
            (
                rate.name,
                rate.nominal,
                format_decimal(rate.value),
                format_decimal(rate.unit_rate),
                format_timestamp(rate.fetched_at_utc),
                rate.code,
                rate.date.isoformat(),
            ),
        )
