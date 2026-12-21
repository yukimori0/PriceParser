from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from .updater import RatesUpdater

logger = logging.getLogger(__name__)


async def run_refresh_loop(updater: RatesUpdater, interval: timedelta) -> None:
    loop = asyncio.get_running_loop()
    period = interval.total_seconds()
    next_tick = loop.time()
    while True:
        await refresh_once(updater)
        now = loop.time()
        next_tick += period
        if next_tick <= now:
            next_tick = now + period - ((now - next_tick) % period)
        await asyncio.sleep(next_tick - now)


async def refresh_once(updater: RatesUpdater) -> None:
    try:
        result = await updater.update(None)
        logger.info(
            "Курсы на %s обновлены: добавлено %d, обновлено %d",
            result.date.isoformat(),
            result.added,
            result.updated,
        )
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("Не удалось обновить курсы валют")
