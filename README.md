# Price-parser

[English](#english) · [Русский](#русский)

---

## English

A small ASP.NET Core (.NET 10) web API that parses the official currency exchange rates of the Central Bank of Russia (CBR) and stores them in SQLite.

### Requirements

- .NET 10 SDK

### Running

```powershell
dotnet run --project src/PriceParser
```

The `priceparser.db` database is created automatically on startup. Rates are refreshed in the background right after startup and then at the interval from the settings. With the `PriceParser` launch profile the API listens on `https://localhost:61477` and `http://localhost:61478`.

### How it works

- `CbrRatesClient` downloads the daily XML from `scripts/XML_daily.asp` on the CBR site (with `date_req` for a specific date).
- `CbrRatesParser` reads the windows-1251 XML, including values in exponential notation.
- `RatesUpdater` upserts the rates for the returned date: new currencies are added, existing ones are updated.
- `RatesRefreshWorker` runs the update on a timer.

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
  "fetchedAtUtc": "2026-12-18T20:03:24.1565472Z"
}
```

`value` is the rate for `nominal` units of the currency, `unitRate` is the rate for one unit. Currency names come from the CBR and are in Russian.

Example response of `POST /api/rates/refresh`:

```json
{ "date": "2026-12-19", "added": 0, "updated": 55 }
```

### Settings (`appsettings.json`)

| Key | Default | Description |
|-----|---------|-------------|
| `ConnectionStrings:Default` | `Data Source=priceparser.db` | SQLite connection string |
| `Cbr:BaseUrl` | `https://www.cbr.ru/` | Rates source address |
| `RatesRefresh:Enabled` | `true` | Background refresh |
| `RatesRefresh:Interval` | `06:00:00` | Background refresh interval |

---

## Русский

Небольшой веб-API на ASP.NET Core (.NET 10), который парсит официальные курсы валют ЦБ РФ и хранит их в SQLite.

### Требования

- .NET 10 SDK

### Запуск

```powershell
dotnet run --project src/PriceParser
```

База `priceparser.db` создаётся автоматически при старте. Курсы обновляются в фоне сразу после запуска и далее с интервалом из настроек. С профилем запуска `PriceParser` API слушает `https://localhost:61477` и `http://localhost:61478`.

### Как это работает

- `CbrRatesClient` загружает ежедневный XML со страницы `scripts/XML_daily.asp` сайта ЦБ (с `date_req` для конкретной даты).
- `CbrRatesParser` разбирает XML в кодировке windows-1251, включая значения в экспоненциальной записи.
- `RatesUpdater` сохраняет курсы на полученную дату: новые валюты добавляются, существующие обновляются.
- `RatesRefreshWorker` запускает обновление по таймеру.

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
  "fetchedAtUtc": "2026-12-18T20:03:24.1565472Z"
}
```

`value` — курс за `nominal` единиц валюты, `unitRate` — курс за одну единицу. Названия валют приходят от ЦБ на русском языке.

Пример ответа `POST /api/rates/refresh`:

```json
{ "date": "2026-12-19", "added": 0, "updated": 55 }
```

### Настройки (`appsettings.json`)

| Ключ | По умолчанию | Описание |
|------|--------------|----------|
| `ConnectionStrings:Default` | `Data Source=priceparser.db` | Строка подключения SQLite |
| `Cbr:BaseUrl` | `https://www.cbr.ru/` | Адрес источника курсов |
| `RatesRefresh:Enabled` | `true` | Фоновое обновление |
| `RatesRefresh:Interval` | `06:00:00` | Интервал фонового обновления |
