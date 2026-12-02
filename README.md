# Deribit Market Data Collector & API

Сервис каждую минуту получает публичные индексные цены BTC/ETH с Deribit,
сохраняет их в PostgreSQL и отдаёт историю через FastAPI. Торговые операции,
баланс и приватные методы биржи вне scope.

## Стек

- Python 3.14, `uv`
- FastAPI + `fastapi-pagination`
- PostgreSQL 17 + SQLAlchemy 2 / SQLModel + Alembic
- Celery 5 + Redis (broker/backend), Celery Beat
- pyTelegramBotAPI (опциональный Telegram bot)
- aiohttp для Deribit transport
- pytest / pytest-asyncio

## Архитектура

```text
Celery Beat ──(каждую минуту)──> Celery Worker
                                     │
                                     ▼
                          CollectionRunner (sync→async)
                                     │
                                     ▼
                          PriceCollectorService
                          │                    │
                          ▼                    ▼
                  DeribitClient        PriceRepository
                  (aiohttp)            (SQLModel/asyncpg)
                          │                    │
                          ▼                    ▼
                    Deribit API          PostgreSQL
                                               ▲
                                               │
FastAPI (uvicorn) ──> PriceQueryService ───────┘
```

Слои:

- `app/api` — HTTP endpoints и dependency providers, без SQL и бизнес-логики;
- `app/application` — use cases, валидация, нормализация, reporting, фабрики;
- `app/domain` — доменные значения (`IndexTicker`);
- `app/infrastructure` — Deribit client, БД, repository, retry policy;
- `app/workers` — Celery app, task и runtime задачи;
- `app/schemas` — Pydantic-схемы запросов/ответов.

## Быстрый старт (Docker Compose)

```bash
cp .env.example .env          # заполнить обязательные DB_PASSWORD (и DB_USER/DB_NAME для Compose)
docker compose up --build
```

Порядок запуска: `db` → `redis` → `migrate` → `test` → `api`, `worker`, `beat`.
Если миграции или тесты падают, runtime-сервисы не стартуют.

- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- OpenAPI JSON: http://localhost:8000/openapi.json
- Health: `GET /health`

## Быстрая проверка

1. Убедиться, что стек поднялся:

```bash
docker compose ps
```

Ожидаются `db` и `redis` в состоянии `healthy`, `migrate` и `test` — `Exited 0`,
`api`, `worker`, `beat` — `Up`.

2. Проверить health:

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

3. Посмотреть сбор в worker'е (Beat запускает задачу раз в минуту):

```bash
docker compose logs -f worker
```

Успешный цикл выглядит так:

```text
price collected: ticker=btc_usd price=... timestamp=... inserted=True duration=...s
price collected: ticker=eth_usd price=... timestamp=... inserted=True duration=...s
price collection finished: requested=2 fetched=2 saved=2 duplicates=0 failed=0
price collection task finished: saved=2 duplicates=0
```

Если в логах `failures`/`failed>0`, смотреть `error_type` и `retryable` в отчёте.
Первые данные появляются после первого тика Beat — до 60 секунд после старта.

4. Проверить данные в PostgreSQL:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -c "select ticker, count(*), max(timestamp) from price_history group by ticker order by ticker;"'
```

5. Проверить API и Postman:

```bash
curl "http://localhost:8000/api/v1/prices?ticker=btc_usd&page=1&size=5"
curl "http://localhost:8000/api/v1/prices/latest?ticker=eth_usd"
curl "http://localhost:8000/api/v1/prices/by-date?ticker=btc_usd&date_from=$(date -u +%F)&date_to=$(date -u +%F)"
```

Готовая коллекция: `postman/deribit-dataservice.postman_collection.json`.
Импортировать в Postman через **Import**, либо прогнать из CLI:

```bash
npx --yes newman@6 run postman/deribit-dataservice.postman_collection.json
```

Коллекция сама подставляет текущую дату и UNIX-окно, проверяет статусы,
пагинацию, границы дат и error handling.

## Локальная разработка

```bash
uv sync                       # зависимости + dev-группа
cp .env.example .env
docker compose up -d db redis
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Celery:

```bash
uv run celery -A app.workers.celery_app:celery_app worker --loglevel=INFO
uv run celery -A app.workers.celery_app:celery_app beat --loglevel=INFO
```

## Настройки

Все runtime-настройки читаются из `.env` / environment через `Settings`
(`app/core/settings.py`). `.env.example` содержит только ключи без значений:
пустые значения игнорируются, поэтому действуют defaults. Обязательно заполнить
`DB_PASSWORD`; для Docker Compose также `DB_USER` и `DB_NAME`, потому что compose
интерполирует их с fail-fast (`:?`).

| Переменная | Назначение | По умолчанию / обязательность |
|---|---|---|
| `DB_HOST` | Хост PostgreSQL | `localhost` |
| `DB_PORT` | Порт PostgreSQL | `5432` |
| `DB_USER` | Пользователь PostgreSQL | `postgres`; в Compose обязателен |
| `DB_PASSWORD` | Пароль PostgreSQL | **обязателен** |
| `DB_NAME` | Имя базы | `deribit`; в Compose обязателен |
| `DB_POOL_PRE_PING` | Проверка соединения из пула | `true` |
| `DERIBIT_BASE_URL` | Базовый URL API (trailing slash обязателен) | `https://test.deribit.com/api/v2/` |
| `DERIBIT_TIMEOUT_SECONDS` | Общий timeout запроса | `10` |
| `DERIBIT_CONNECT_TIMEOUT_SECONDS` | Timeout соединения | `5` |
| `DERIBIT_SOCK_READ_TIMEOUT_SECONDS` | Timeout чтения | `10` |
| `DERIBIT_RETRY_ATTEMPTS` | Попытки transport-retry в клиенте | `3` |
| `DERIBIT_RETRY_BACKOFF_SECONDS` | Базовая задержка backoff | `0.5` |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis URL | `redis://localhost:6379/0` |
| `COLLECTION_INTERVAL_SECONDS` | Интервал Beat | `60` |
| `TELEGRAM_BOT_TOKEN` | Токен BotFather; без него бот отключён | — |
| `TELEGRAM_HISTORY_PAGE_SIZE` | Записей на страницу истории в боте | `5`, `1..10` |
| `TELEGRAM_POLLING_TIMEOUT_SECONDS` | Long-polling timeout | `30` |
| `LOG_LEVEL` | Уровень логирования (включая Celery) | `INFO` |

## API

Префикс: `/api/v1`. Параметр `ticker` обязателен во всех методах; регистр и
окружающие пробелы нормализуются (`BTC_USD` = `btc_usd`).

### `GET /api/v1/prices`

История по тикеру, новые записи первыми, с пагинацией.

| Query | Тип | Описание |
|---|---|---|
| `ticker` | string | `btc_usd` / `eth_usd` |
| `page` | int ≥ 1 | Номер страницы, по умолчанию `1` |
| `size` | int 1..100 | Размер страницы, по умолчанию `50` |

```http
GET /api/v1/prices?ticker=btc_usd&page=1&size=50
```

```json
{
  "items": [
    {"ticker": "btc_usd", "price": "94500.12", "timestamp": 1796032966}
  ],
  "total": 1,
  "page": 1,
  "size": 50,
  "pages": 1
}
```

### `GET /api/v1/prices/latest`

Последняя сохранённая цена по тикеру. `404`, если записей нет.

```http
GET /api/v1/prices/latest?ticker=eth_usd
```

### `GET /api/v1/prices/by-date`

История за диапазон `[date_from, date_to]` (включительно) с пагинацией.

| Query | Тип | Описание |
|---|---|---|
| `ticker` | string | `btc_usd` / `eth_usd` |
| `date_from` | ISO 8601 / UNIX seconds | Начало периода включительно |
| `date_to` | ISO 8601 / UNIX seconds | Конец периода включительно |
| `page`, `size` | int | Как в `/prices` |

```http
GET /api/v1/prices/by-date?ticker=btc_usd&date_from=2024-05-01&date_to=2024-05-01
GET /api/v1/prices/by-date?ticker=btc_usd&date_from=1714521600&date_to=1714607999
```

Поддерживаемые форматы границ: `2024-05-01`, `2024-05-01T12:00:00`,
`2024-05-01 12:00:00`, `2024-05-01T12:00:00Z`, `2024-05-01T15:00:00+03:00`,
`20240501T120000`, UNIX seconds (query-значение из 9+ цифр; `YYYYMMDD` из 8 цифр остаётся датой). Дата без времени покрывает весь день
(`00:00:00`–`23:59:59` UTC); две одинаковые даты выбирают весь день.

Коды ответов:

- `200` — успешная выборка, включая пустую;
- `404` — `/prices/latest` без записей;
- `422` — неизвестный ticker, неверный период или пагинация;
- `500` — непредвиденная ошибка без traceback в ответе.

## Telegram bot

Бот — отдельный опциональный сервис. Он не обращается к Deribit и не пишет в БД:
читает данные через `PriceQueryService` и отвечает в HTML.

1. Получить токен у [@BotFather](https://t.me/BotFather).
2. Заполнить в `.env`:

```dotenv
TELEGRAM_BOT_TOKEN=123456:replace-me
```

3. Запустить только бота (или весь стек с ботом):

```bash
docker compose --profile telegram up -d bot
# весь стек:
docker compose --profile telegram up -d
```

Без профиля `telegram` контейнер бота не создаётся, поэтому `docker compose up`
работает без токена. Если профиль включён без токена, бот пишет warning и
завершается с кодом 0 без restart-loop (`restart: on-failure`).

Команды:

| Команда | Назначение |
|---|---|
| `/start` | приветствие и кнопки тикеров |
| `/help` | справка и форматы дат |
| `/latest [ticker]` | последняя цена по тикеру; без аргумента — кнопки |
| `/prices [ticker] [page]` | все сохранённые данные по тикеру с пагинацией |
| `/by_date <ticker> <date_from> [date_to]` | диапазон `[from, to]`, одна дата = весь день |

Особенности:

- ответы в `HTML`, все динамические значения экранируются;
- время отображается в UTC;
- даты принимаются как `2024-05-01`, ISO datetime или UNIX seconds;
- любой ввод (неизвестная команда, текст, медиа, битая кнопка) получает ответ;
- одновременно должен работать один polling-инстанс;
- команды публикуются в нативное меню Telegram (`set_my_commands`), поэтому доступны через кнопку меню рядом с полем ввода.

## База данных

Таблица `price_history`: `id BIGINT identity`, `ticker`, `price NUMERIC(28,12)`,
`timestamp BIGINT` (UNIX seconds), unique `(ticker, timestamp)`, check `price > 0`.

Схема управляется только Alembic:

```bash
uv run alembic upgrade head
uv run alembic downgrade -1
uv run alembic check
```

`create_all()` при старте приложения не вызывается.

## Тесты

```bash
uv run pytest                      # весь набор
uv run pytest -m 'not live'        # без реальных запросов к Deribit testnet
```

- Deribit client тестируется против реального публичного testnet API (маркер `live`);
- application/API тесты используют детерминированные дубли;
- integration-тесты работают с отдельной БД `deribit_test`, которая создаётся и
  мигрируется автоматически; рабочая БД не затрагивается;
- в Docker Compose тесты запускаются отдельным сервисом до старта API/worker/beat.

## Design decisions

| Решение | Обоснование |
|---|---|
| `public/get_index_price` | ТЗ требует index price, а не last trade |
| Публичный API без auth | Индексные цены доступны без приватного ключа |
| HTTP polling раз в минуту | Частота сбора не требует WebSocket |
| `aiohttp` | Соответствует async-стеку и живёт в lifecycle процесса |
| Raw payload в client | Transport/decode отдельно от валидации JSON-RPC в application layer |
| Optional `RetryPolicy` | Нет скрытых retry без явной policy в composition root |
| `Decimal` + `NUMERIC(28,12)` | Без погрешностей binary float |
| UNIX seconds | Соответствует ТЗ и минутному интервалу |
| Timestamp приложения | В ответе Deribit нет времени измерения |
| Идемпотентный upsert | `ON CONFLICT DO NOTHING` по `(ticker, timestamp)`, first-write wins |
| PostgreSQL | Основное долговременное хранилище |
| Redis | Только Celery broker/backend, не хранилище цен |
| Worker + Beat раздельно | Разделение выполнения и расписания |
| Fresh container на запуск worker-задачи | Loop-bound ресурсы нельзя переиспользовать между event loop'ами |
| Pagination | История растёт на ~1 млн строк в год на тикер |
| Multi-stage Docker | Runtime image без build tools и cache |
| Отдельная test DB | Защита рабочих данных |

## Ограничения и допущения

- Только публичные методы Deribit, авторизация не нужна.
- Собираются только BTC/ETH (`IndexTicker`).
- Retry транспорта — в клиенте; task не дублирует retry, потеря одного тика
  компенсируется следующим запуском Beat.
- Timestamp — время получения ответа приложением, не биржевое.
- `estimated_delivery_price` не сохраняется.
- Telegram bot и расширенная наблюдаемость — вне текущего этапа.
- Публикация в GitLab выполняется владельцем репозитория: remote в проекте не
  настроен.

## Структура проекта

```text
app/
├── api/                 # endpoints и FastAPI dependencies
├── application/         # use cases, validation, normalization, reporting
├── core/                # settings, container, logging, exceptions
├── domain/              # IndexTicker
├── infrastructure/      # Deribit client, БД, repository, retry
├── schemas/             # Pydantic request/response schemas
└── workers/             # Celery app, task, collection runtime
migrations/              # Alembic
tests/                   # unit/integration/live тесты
```
