from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

SETTINGS_ENV = "PRICEPARSER_SETTINGS"
DEFAULT_SETTINGS_FILE = "settings.json"

_TIMESPAN_RE = re.compile(r"^(?:(\d+)\.)?(\d{1,2}):(\d{1,2})(?::(\d{1,2})(?:\.(\d{1,7}))?)?$")


def parse_interval(text: str) -> timedelta:
    match = _TIMESPAN_RE.match(text.strip())
    if not match:
        raise ValueError(f"Некорректный интервал: '{text}'")
    days, hours, minutes, seconds, fraction = match.groups()
    if int(hours) > 23 or int(minutes) > 59 or int(seconds or 0) > 59:
        raise ValueError(f"Некорректный интервал: '{text}'")
    result = timedelta(
        days=int(days or 0),
        hours=int(hours),
        minutes=int(minutes),
        seconds=int(seconds or 0),
        microseconds=int((fraction or "0").ljust(7, "0")) // 10,
    )
    if result <= timedelta(0):
        raise ValueError(f"Интервал должен быть положительным: '{text}'")
    return result


@dataclass(frozen=True)
class Settings:
    database: str = "priceparser.db"
    cbr_base_url: str = "https://www.cbr.ru/"
    refresh_enabled: bool = True
    refresh_interval: timedelta = field(default_factory=lambda: timedelta(hours=6))
    host: str = "127.0.0.1"
    port: int = 61478
    log_level: str = "INFO"


def _get(data: dict[str, Any], *path: str) -> Any:
    node: Any = data
    for key in path:
        if not isinstance(node, dict) or key not in node:
            return None
        node = node[key]
    return node


def _to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def load_settings(path: str | os.PathLike[str] | None = None) -> Settings:
    file = Path(path or os.environ.get(SETTINGS_ENV) or DEFAULT_SETTINGS_FILE)
    data: dict[str, Any] = {}
    if file.is_file():
        data = json.loads(file.read_text(encoding="utf-8"))

    defaults = Settings()
    values: dict[str, Any] = {
        "database": _get(data, "Database"),
        "cbr_base_url": _get(data, "Cbr", "BaseUrl"),
        "refresh_enabled": _get(data, "RatesRefresh", "Enabled"),
        "refresh_interval": _get(data, "RatesRefresh", "Interval"),
        "host": _get(data, "Server", "Host"),
        "port": _get(data, "Server", "Port"),
        "log_level": _get(data, "LogLevel"),
    }

    env = {
        "database": "PRICEPARSER_DATABASE",
        "cbr_base_url": "PRICEPARSER_CBR_BASE_URL",
        "refresh_enabled": "PRICEPARSER_REFRESH_ENABLED",
        "refresh_interval": "PRICEPARSER_REFRESH_INTERVAL",
        "host": "PRICEPARSER_HOST",
        "port": "PRICEPARSER_PORT",
        "log_level": "PRICEPARSER_LOG_LEVEL",
    }
    for key, var in env.items():
        if var in os.environ:
            values[key] = os.environ[var]

    return Settings(
        database=str(values["database"] or defaults.database),
        cbr_base_url=str(values["cbr_base_url"] or defaults.cbr_base_url),
        refresh_enabled=defaults.refresh_enabled
        if values["refresh_enabled"] is None
        else _to_bool(values["refresh_enabled"]),
        refresh_interval=defaults.refresh_interval
        if values["refresh_interval"] is None
        else parse_interval(str(values["refresh_interval"])),
        host=str(values["host"] or defaults.host),
        port=int(values["port"] or defaults.port),
        log_level=str(values["log_level"] or defaults.log_level).upper(),
    )
