from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from .client import CbrRatesClient, RatesSource
from .config import Settings, load_settings
from .db import CurrencyRate, Database
from .parser import CbrParseError
from .updater import RatesUpdater, UpdateResult, utc_now
from .worker import run_refresh_loop

logger = logging.getLogger(__name__)

MAX_HISTORY_DAYS = 366
DEFAULT_HISTORY_DAYS = 30

_PROBLEM_TYPES = {
    400: "https://tools.ietf.org/html/rfc9110#section-15.5.1",
    404: "https://tools.ietf.org/html/rfc9110#section-15.5.5",
    405: "https://tools.ietf.org/html/rfc9110#section-15.5.6",
    500: "https://tools.ietf.org/html/rfc9110#section-15.6.1",
    502: "https://tools.ietf.org/html/rfc9110#section-15.6.3",
}
_STATUS_TITLES = {
    400: "Bad Request",
    404: "Not Found",
    405: "Method Not Allowed",
    500: "An error occurred while processing your request.",
    502: "Bad Gateway",
}


def _json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def json_response(content: Any, status_code: int = 200, media_type: str = "application/json") -> Response:
    body = json.dumps(content, ensure_ascii=False, default=_json_default, separators=(",", ":"))
    return Response(body.encode("utf-8"), status_code=status_code, media_type=media_type)


def problem(status: int, title: str | None = None) -> Response:
    content: dict[str, Any] = {
        "type": _PROBLEM_TYPES.get(status, "about:blank"),
        "title": title or _STATUS_TITLES.get(status, "Error"),
        "status": status,
    }
    return json_response(content, status, media_type="application/problem+json")


def format_utc(value: datetime) -> str:
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc)
    return value.replace(tzinfo=None).isoformat(timespec="microseconds") + "Z"


def rate_dto(rate: CurrencyRate) -> dict[str, Any]:
    return {
        "code": rate.code,
        "name": rate.name,
        "nominal": rate.nominal,
        "value": rate.value,
        "unitRate": rate.unit_rate,
        "date": rate.date.isoformat(),
        "fetchedAtUtc": format_utc(rate.fetched_at_utc),
    }


def update_result_dto(result: UpdateResult) -> dict[str, Any]:
    return {"date": result.date.isoformat(), "added": result.added, "updated": result.updated}


def is_valid_code(code: str) -> bool:
    return len(code) == 3 and all(("A" <= c <= "Z") or ("a" <= c <= "z") for c in code)


def invalid_code(code: str) -> Response:
    return problem(400, f"Некорректный код валюты: '{code}'")


class _BadDate(Exception):
    def __init__(self, name: str, value: str) -> None:
        self.name = name
        self.value = value


def _parse_date_param(request: Request, name: str) -> date | None:
    raw = request.query_params.get(name)
    if raw is None or raw == "":
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise _BadDate(name, raw) from None


def create_app(
    settings: Settings | None = None,
    *,
    source: RatesSource | None = None,
    clock: Callable[[], datetime] = utc_now,
) -> FastAPI:
    settings = settings or load_settings()
    db = Database(settings.database)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db.ensure_created()
        http: httpx.AsyncClient | None = None
        rates_source = source
        if rates_source is None:
            http = CbrRatesClient.create_http_client(settings.cbr_base_url)
            rates_source = CbrRatesClient(http)
        app.state.updater = RatesUpdater(db, rates_source, clock)

        worker: asyncio.Task[None] | None = None
        if settings.refresh_enabled:
            worker = asyncio.create_task(run_refresh_loop(app.state.updater, settings.refresh_interval))
        try:
            yield
        finally:
            if worker is not None:
                worker.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await worker
            if http is not None:
                await http.aclose()

    app = FastAPI(title="PriceParser", lifespan=lifespan)
    app.state.db = db

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException) -> Response:
        response = problem(exc.status_code)
        if exc.headers:
            response.headers.update(exc.headers)
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, __: RequestValidationError) -> Response:
        return problem(400)

    @app.exception_handler(_BadDate)
    async def bad_date(_: Request, exc: _BadDate) -> Response:
        return problem(400, f"Некорректная дата в параметре {exc.name}: '{exc.value}'")

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception) -> Response:
        logger.error("Необработанная ошибка", exc_info=exc)
        return problem(500)

    @app.get("/health")
    def health() -> Response:
        return json_response({"status": "ok"})

    @app.get("/api/rates")
    @app.get("/api/rates/", include_in_schema=False)
    def get_latest_all() -> Response:
        latest = db.latest_date()
        if latest is None:
            return json_response([])
        return json_response([rate_dto(r) for r in db.rates_on(latest)])

    @app.get("/api/rates/{code}")
    def get_latest(code: str) -> Response:
        if not is_valid_code(code):
            return invalid_code(code)
        normalized = code.upper()
        rate = db.latest_rate(normalized)
        if rate is None:
            return problem(404, f"Курс валюты {normalized} не найден")
        return json_response(rate_dto(rate))

    @app.get("/api/rates/{code}/history")
    def get_history(code: str, request: Request) -> Response:
        if not is_valid_code(code):
            return invalid_code(code)
        from_date = _parse_date_param(request, "from")
        to_date = _parse_date_param(request, "to")

        end = to_date or clock().astimezone(timezone.utc).date()
        start = from_date or end - timedelta(days=DEFAULT_HISTORY_DAYS)

        if start > end:
            return problem(400, "Параметр from не может быть позже to")
        if (end - start).days > MAX_HISTORY_DAYS:
            return problem(400, f"Период не может превышать {MAX_HISTORY_DAYS} дней")

        rates = db.history(code.upper(), start, end)
        return json_response([rate_dto(r) for r in rates])

    @app.post("/api/rates/refresh")
    async def refresh(request: Request) -> Response:
        rates_date = _parse_date_param(request, "date")
        updater: RatesUpdater = request.app.state.updater
        try:
            result = await updater.update(rates_date)
        except (httpx.HTTPError, CbrParseError) as ex:
            logger.warning("Источник курсов недоступен или вернул некорректные данные", exc_info=ex)
            return problem(502, "Не удалось получить курсы от ЦБ РФ")
        return json_response(update_result_dto(result))

    return app
