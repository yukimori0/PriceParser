from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timezone

from .client import RatesSource
from .db import CurrencyRate, Database
from .parser import ParsedRates


@dataclass(frozen=True)
class UpdateResult:
    date: date
    added: int
    updated: int


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RatesUpdater:
    def __init__(self, db: Database, source: RatesSource, clock: Callable[[], datetime] = utc_now) -> None:
        self._db = db
        self._source = source
        self._clock = clock

    async def update(self, rates_date: date | None = None) -> UpdateResult:
        parsed = await self._source.get_rates(rates_date)
        fetched_at = self._clock()
        return await asyncio.to_thread(self._save, parsed, fetched_at)

    def _save(self, parsed: ParsedRates, fetched_at: datetime) -> UpdateResult:
        added = updated = 0
        seen: set[str] = set()
        with self._db.connect() as conn:
            existing = self._db.existing_codes(conn, parsed.date)
            for rate in parsed.rates:
                if rate.code in seen:
                    continue
                seen.add(rate.code)

                entity = CurrencyRate(
                    id=None,
                    code=rate.code,
                    name=rate.name,
                    nominal=rate.nominal,
                    value=rate.value,
                    unit_rate=rate.unit_rate,
                    date=parsed.date,
                    fetched_at_utc=fetched_at,
                )
                if rate.code in existing:
                    self._db.update(conn, entity)
                    updated += 1
                else:
                    self._db.insert(conn, entity)
                    added += 1
        return UpdateResult(parsed.date, added, updated)
