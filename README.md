# Price-parser

[English](#english) · [Русский](#русский)

---

## English

A small Python web API (FastAPI) that parses the official currency exchange rates of the Central Bank of Russia (CBR) and stores them in SQLite.

### Requirements

- Python 3.11+

### Running

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
python -m priceparser
```

The `priceparser.db` database is created automatically on startup. Rates are refreshed in the background right after startup and then at the interval from the settings. By default the API listens on `http://127.0.0.1:61478`; interactive docs are at `/docs`.

### How it works

- `client.py` (`CbrRatesClient`) downloads the daily XML from `scripts/XML_daily.asp` on the CBR site (with `date_req` for a specific date).
- `parser.py` reads the windows-1251 XML, including values in exponential notation.
- `updater.py` (`RatesUpdater`) upserts the rates for the returned date: new currencies are added, existing ones are updated.
- `worker.py` runs the update on a timer.

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/api/rates` | All rates for the latest loaded date (empty array if nothing is loaded yet) |
| GET | `/api/rates/{code}` | Latest rate of a currency, e.g. `/api/rates/USD` |
| GET | `/api/rates/{code}/history?from=2026-12-01&to=2026-12-31` | Rate history for a period (last 30 days by default, at most 366 days) |
| POST | `/api/rates/refresh?date=2026-12-10` | Load rates from the CBR site (without `date` — for the current date) |

The currency code is three Latin letters and is case-insensitive (`usd` = `USD`).

Errors are returned as ProblemDetails: `400` for an invalid currency code or period, `404` if the rate is not found, `502` if the CBR is unavailable or returned invalid data.

Example response of `GET /api/rates/USD`:

```json
{
  "code": "USD",
  "name": "Доллар США",
  "nominal": 1,
  "value": 83.4458,
  "unitRate": 83.4458,
  "date": "2026-12-19",
  "fetchedAtUtc": "2026-12-18T20:03:24.156547Z"
}
```

`value` is the rate for `nominal` units of the currency, `unitRate` is the rate for one unit. Currency names come from the CBR and are in Russian.

Example response of `POST /api/rates/refresh`:

```json
{ "date": "2026-12-19", "added": 0, "updated": 55 }
```

### Settings (`settings.json`)

| Key | Environment variable | Default | Description |
|-----|----------------------|---------|-------------|
| `Database` | `PRICEPARSER_DATABASE` | `priceparser.db` | SQLite database file |
| `Cbr.BaseUrl` | `PRICEPARSER_CBR_BASE_URL` | `https://www.cbr.ru/` | Rates source address |
| `RatesRefresh.Enabled` | `PRICEPARSER_REFRESH_ENABLED` | `true` | Background refresh |
| `RatesRefresh.Interval` | `PRICEPARSER_REFRESH_INTERVAL` | `06:00:00` | Background refresh interval (`[d.]hh:mm:ss`) |
| `Server.Host` | `PRICEPARSER_HOST` | `127.0.0.1` | Listen address |
| `Server.Port` | `PRICEPARSER_PORT` | `61478` | Listen port |
| `LogLevel` | `PRICEPARSER_LOG_LEVEL` | `INFO` | Log level |

The settings file is read from the current directory; another path can be set in `PRICEPARSER_SETTINGS`. Environment variables override the file.

---

## Русский

Небольшой веб-API на Python (FastAPI), который парсит официальные курсы валют ЦБ РФ и хранит их в SQLite.

### Требования

- Python 3.11+

### Запуск

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
python -m priceparser
```

База `priceparser.db` создаётся автоматически при старте. Курсы обновляются в фоне сразу после запуска и далее с интервалом из настроек. По умолчанию API слушает `http://127.0.0.1:61478`, интерактивная документация — `/docs`.

### Как это работает

- `client.py` (`CbrRatesClient`) загружает ежедневный XML со страницы `scripts/XML_daily.asp` сайта ЦБ (с `date_req` для конкретной даты).
- `parser.py` разбирает XML в кодировке windows-1251, включая значения в экспоненциальной записи.
- `updater.py` (`RatesUpdater`) сохраняет курсы на полученную дату: новые валюты добавляются, существующие обновляются.
- `worker.py` запускает обновление по таймеру.

### Эндпоинты

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/health` | Проверка работоспособности |
| GET | `/api/rates` | Все курсы на последнюю загруженную дату (пустой массив, если данных ещё нет) |
| GET | `/api/rates/{code}` | Последний курс валюты, например `/api/rates/USD` |
| GET | `/api/rates/{code}/history?from=2026-12-01&to=2026-12-31` | История курса за период (по умолчанию последние 30 дней, не больше 366) |
| POST | `/api/rates/refresh?date=2026-12-10` | Загрузить курсы с сайта ЦБ (без `date` — на текущую дату) |

Код валюты — три латинские буквы, регистр не важен (`usd` = `USD`).

Ошибки возвращаются в формате ProblemDetails: `400` для некорректного кода валюты или периода, `404` если курс не найден, `502` если ЦБ недоступен или вернул некорректные данные.

Пример ответа `GET /api/rates/USD`:

```json
{
  "code": "USD",
  "name": "Доллар США",
  "nominal": 1,
  "value": 83.4458,
  "unitRate": 83.4458,
  "date": "2026-12-19",
  "fetchedAtUtc": "2026-12-18T20:03:24.156547Z"
}
```

`value` — курс за `nominal` единиц валюты, `unitRate` — курс за одну единицу. Названия валют приходят от ЦБ на русском языке.

Пример ответа `POST /api/rates/refresh`:

```json
{ "date": "2026-12-19", "added": 0, "updated": 55 }
```

### Настройки (`settings.json`)

| Ключ | Переменная окружения | По умолчанию | Описание |
|------|----------------------|--------------|----------|
| `Database` | `PRICEPARSER_DATABASE` | `priceparser.db` | Файл базы SQLite |
| `Cbr.BaseUrl` | `PRICEPARSER_CBR_BASE_URL` | `https://www.cbr.ru/` | Адрес источника курсов |
| `RatesRefresh.Enabled` | `PRICEPARSER_REFRESH_ENABLED` | `true` | Фоновое обновление |
| `RatesRefresh.Interval` | `PRICEPARSER_REFRESH_INTERVAL` | `06:00:00` | Интервал фонового обновления (`[d.]hh:mm:ss`) |
| `Server.Host` | `PRICEPARSER_HOST` | `127.0.0.1` | Адрес для прослушивания |
| `Server.Port` | `PRICEPARSER_PORT` | `61478` | Порт |
| `LogLevel` | `PRICEPARSER_LOG_LEVEL` | `INFO` | Уровень логирования |

Файл настроек ищется в текущей папке, другой путь можно задать в `PRICEPARSER_SETTINGS`. Переменные окружения переопределяют файл.
