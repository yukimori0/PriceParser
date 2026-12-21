from __future__ import annotations

from datetime import date
from typing import Protocol

import httpx

from . import parser
from .parser import ParsedRates

USER_AGENT = "PriceParser/1.0"
TIMEOUT_SECONDS = 20.0


class RatesSource(Protocol):
    async def get_rates(self, rates_date: date | None) -> ParsedRates: ...


class CbrRatesClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    @staticmethod
    def create_http_client(base_url: str) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=base_url,
            timeout=TIMEOUT_SECONDS,
            headers={"User-Agent": USER_AGENT},
            follow_redirects=True,
        )

    async def get_rates(self, rates_date: date | None) -> ParsedRates:
        params = None if rates_date is None else {"date_req": rates_date.strftime("%d/%m/%Y")}
        response = await self._http.get("scripts/XML_daily.asp", params=params)
        response.raise_for_status()
        return parser.parse(response.content)
