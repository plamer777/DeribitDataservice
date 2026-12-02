[English](README.md) | [Русский](README.ru.md)

# Deribit Market Data Collector & API

Every minute the service fetches public BTC/ETH index prices from Deribit, stores
them in PostgreSQL, and exposes the history through FastAPI. Trading operations,
balances, and private exchange methods are out of scope.

## Stack

- Python 3.14, `uv`
- FastAPI + `fastapi-pagination`
- PostgreSQL 17 + SQLAlchemy 2 / SQLModel + Alembic
- Celery 5 + Redis (broker/backend), Celery Beat
- aiohttp for Deribit transport
- pyTelegramBotAPI for the optional Telegram bot
- pytest / pytest-asyncio

## Architecture

```text
Celery Beat ──(every minute)──> Celery Worker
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

Layers:

- `app/api` — HTTP endpoints and FastAPI dependency providers; no SQL or business logic;
- `app/application` — use cases, validation, normalization, reporting, factories;
- `app/domain` — domain values (`IndexTicker`);
- `app/infrastructure` — Deribit client, database, repository, retry policy;
- `app/workers` — Celery app, task, and collection runtime;
- `app/bots/telegram` — optional Telegram presentation layer;
- `app/schemas` — Pydantic request/response schemas.

## Quick start (Docker Compose)

```bash
cp .env.example .env          # fill required DB_PASSWORD (and DB_USER/DB_NAME for Compose)
docker compose up --build     # without Telegram bot
```

With the bot:

```bash
# fill TELEGRAM_BOT_TOKEN in .env
docker compose --profile telegram up --build
```

Startup order: `db` → `redis` → `migrate` → `test` → `api`, `worker`, `beat`.
If migrations or tests fail, runtime services do not start.

- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- OpenAPI JSON: http://localhost:8000/openapi.json
- Health: `GET /health`

## Quick verification

1. Check that the stack is running:

```bash
docker compose ps
```

`db` and `redis` should be `healthy`, `migrate` and `test` should exit `0`,
`api`, `worker`, and `beat` should be `Up`.

2. Check health:

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

3. Watch collection in the worker (Beat runs it once a minute):

```bash
docker compose logs -f worker
```

A successful cycle looks like:

```text
price collected: ticker=btc_usd price=... timestamp=... inserted=True duration=...s
price collected: ticker=eth_usd price=... timestamp=... inserted=True duration=...s
price collection finished: requested=2 fetched=2 saved=2 duplicates=0 failed=0
price collection task finished: saved=2 duplicates=0
```

If `failed > 0`, inspect `error_type` and `retryable` in the report. The first
data appears after the first Beat tick, within 60 seconds after startup.

4. Check PostgreSQL:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -c "select ticker, count(*), max(timestamp) from price_history group by ticker order by ticker;"'
```

5. Check the API and Postman:

```bash
curl "http://localhost:8000/api/v1/prices?ticker=btc_usd&page=1&size=5"
curl "http://localhost:8000/api/v1/prices/latest?ticker=eth_usd"
curl "http://localhost:8000/api/v1/prices/by-date?ticker=btc_usd&date_from=$(date -u +%F)&date_to=$(date -u +%F)"
```

A ready-to-use collection is available at
`postman/deribit-dataservice.postman_collection.json`. Import it into Postman via
**Import**, or run it from the CLI:

```bash
npx --yes newman@6 run postman/deribit-dataservice.postman_collection.json
```

The collection fills the current date and UNIX window automatically and checks
status codes, pagination, date boundaries, and error handling.

## Local development

```bash
uv sync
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

## Configuration

All runtime settings are read from `.env` / environment through `Settings`
(`app/core/settings.py`). `.env.example` contains keys only: empty values are
ignored, so defaults apply. `DB_PASSWORD` is always required; for Docker Compose
`DB_USER` and `DB_NAME` are also required because Compose interpolates them with
fail-fast (`:?`).

| Variable | Purpose | Default / requirement |
|---|---|---|
| `DB_HOST` | PostgreSQL host | `localhost` |
| `DB_PORT` | PostgreSQL port | `5432` |
| `DB_USER` | PostgreSQL user | `postgres`; required by Compose |
| `DB_PASSWORD` | PostgreSQL password | **required** |
| `DB_NAME` | Database name | `deribit`; required by Compose |
| `DB_POOL_PRE_PING` | Check pooled connections | `true` |
| `DERIBIT_BASE_URL` | API base URL (trailing slash required) | `https://test.deribit.com/api/v2/` |
| `DERIBIT_TIMEOUT_SECONDS` | Total request timeout | `10` |
| `DERIBIT_CONNECT_TIMEOUT_SECONDS` | Connection timeout | `5` |
| `DERIBIT_SOCK_READ_TIMEOUT_SECONDS` | Read timeout | `10` |
| `DERIBIT_RETRY_ATTEMPTS` | Transport retry attempts in the client | `3` |
| `DERIBIT_RETRY_BACKOFF_SECONDS` | Base backoff delay | `0.5` |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis URLs | `redis://localhost:6379/0` |
| `COLLECTION_INTERVAL_SECONDS` | Beat interval | `60` |
| `TELEGRAM_BOT_TOKEN` | BotFather token; bot is disabled without it | — |
| `TELEGRAM_HISTORY_PAGE_SIZE` | History records per bot page | `5`, range `1..10` |
| `TELEGRAM_POLLING_TIMEOUT_SECONDS` | Long-polling timeout | `30` |
| `TELEGRAM_STARTUP_ATTEMPTS` | Bot startup attempts | `3` |
| `TELEGRAM_STARTUP_RETRY_DELAY_SECONDS` | Delay between startup attempts | `5` |
| `LOG_LEVEL` | Logging level (including Celery) | `INFO` |

## API

Prefix: `/api/v1`. The `ticker` parameter is required in every method; case and
surrounding whitespace are normalized (`BTC_USD` = `btc_usd`).

### `GET /api/v1/prices`

History for a ticker, newest first, paginated.

| Query | Type | Description |
|---|---|---|
| `ticker` | string | `btc_usd` / `eth_usd` |
| `page` | int ≥ 1 | Page number, default `1` |
| `size` | int 1..100 | Page size, default `50` |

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

Latest stored price for a ticker. Returns `404` when the ticker has no records.

```http
GET /api/v1/prices/latest?ticker=eth_usd
```

### `GET /api/v1/prices/by-date`

History inside the inclusive range `[date_from, date_to]`, paginated.

| Query | Type | Description |
|---|---|---|
| `ticker` | string | `btc_usd` / `eth_usd` |
| `date_from` | ISO 8601 / UNIX seconds | Inclusive start |
| `date_to` | ISO 8601 / UNIX seconds | Inclusive end |
| `page`, `size` | int | Same as `/prices` |

```http
GET /api/v1/prices/by-date?ticker=btc_usd&date_from=2024-05-01&date_to=2024-05-01
GET /api/v1/prices/by-date?ticker=btc_usd&date_from=1714521600&date_to=1714607999
```

Supported boundaries: `2024-05-01`, `2024-05-01T12:00:00`,
`2024-05-01 12:00:00`, `2024-05-01T12:00:00Z`, `2024-05-01T15:00:00+03:00`,
`20240501T120000`, and UNIX seconds. A date without time covers the whole day
(`00:00:00`–`23:59:59` UTC); two equal dates select that whole day.

Status codes:

- `200` — successful read, including an empty result;
- `404` — `/prices/latest` with no records;
- `422` — unknown ticker, invalid period, or invalid pagination;
- `500` — unexpected error without a traceback in the response.

## Telegram bot

The bot is an optional separate service. It does not call Deribit and does not
write to the database: it reads through `PriceQueryService` and replies in HTML.

1. Get a token from [@BotFather](https://t.me/BotFather).
2. Fill `.env`:

```dotenv
TELEGRAM_BOT_TOKEN=123456:replace-me
```

3. Start only the bot (or the whole stack with the bot):

```bash
docker compose --profile telegram up -d bot
# whole stack:
docker compose --profile telegram up -d
```

Without the `telegram` profile the bot container is not created, so
`docker compose up` works without a token. The profile is an explicit opt-in:
if it is enabled without `TELEGRAM_BOT_TOKEN`, the bot logs an error and exits
with code `1`. The service uses `restart: "no"`, so there is no restart loop;
after setting the token, start the container again. On a temporary startup
failure the bot makes 3 attempts with a 5-second delay, then exits with code `1`.

Commands:

| Command | Purpose |
|---|---|
| `/start` | Greeting and ticker buttons |
| `/help` | Help and date formats |
| `/latest [ticker]` | Latest price; without a ticker, show buttons |
| `/prices [ticker] [page]` | All stored data for a ticker; manual page or `◀/▶` buttons |
| `/by_date <ticker> <date_from> [date_to]` | Inclusive range `[from, to]`; one date means the whole day |

Details:

- replies use HTML and escape every dynamic value;
- timestamps are shown in UTC;
- dates accept `2024-05-01`, ISO datetime, or UNIX seconds;
- every input (unknown command, text, media, stale button) receives a reply;
- only one polling instance should run;
- commands are published to the native Telegram menu (`set_my_commands`) and are
  available through the menu button next to the input field.

## Database

Table `price_history`: `id BIGINT identity`, `ticker`, `price NUMERIC(28,12)`,
`timestamp BIGINT` (UNIX seconds), unique `(ticker, timestamp)`, check `price > 0`.

Schema is managed only by Alembic:

```bash
uv run alembic upgrade head
uv run alembic downgrade -1
uv run alembic check
```

`create_all()` is not called at application startup.

## Tests

```bash
uv run pytest                      # full suite
uv run pytest -m 'not live'        # without real Deribit API calls
```

- Deribit client contract tests run against the real public API (marker `live`);
- application/API/Telegram tests use deterministic mocks/stubs at boundaries;
- integration tests use a separate `deribit_test` database, created and migrated
  automatically; the working database is untouched;
- Docker Compose runs tests in a separate service before API/worker/beat start.

## Design decisions

| Decision | Rationale |
|---|---|
| `public/get_index_price` | The task requires an index price, not the last trade or a specific contract price. The index is calculated across several exchanges and is better suited for a historical series. |
| Public API without authorization | The exchange method is public, so no keys are needed. This simplifies setup and avoids private-key leakage; the application does not request balances, positions, or trading operations. |
| HTTP polling once a minute | Data is needed once a minute, so a persistent WebSocket connection gives no benefit. HTTP is easier to control, retry, and diagnose. |
| `aiohttp` | The client is asynchronous and runs in the same event loop as the API and worker, so it does not block other work. The session is created at container startup and closed at shutdown. |
| Client returns the raw payload | The client only handles transport and JSON decoding; envelope/result validation belongs to the application layer. This keeps the client independent of business rules and centralizes format errors. |
| Retry policy is passed explicitly | Without a policy, a request is made once, with no hidden retries. Retries are enabled only at the composition point where the budget and delay are configured. |
| `Decimal` and `NUMERIC(28,12)` | Binary floating point cannot represent many decimal prices exactly. `Decimal` in code and `NUMERIC` in the database preserve precision for financial values and comparisons. |
| UNIX seconds | The task requires this format and it is sufficient for a minute interval. An integer is easy to store, compare, index, and pass through the API. |
| Application captures time | Deribit does not return the measurement time in the response, so the application stores the moment it received the response. This is service time, not exchange time, and is documented explicitly. |
| Idempotent insert | The unique `(ticker, timestamp)` key prevents duplicates. On replay the first row is kept, so a repeated task cannot corrupt history. |
| PostgreSQL | The primary long-term history store: it supports transactions, constraints, and indexes. Redis is not suitable for long-term price storage. |
| Redis only for Celery | Redis is the Celery broker/result backend, not a price store. If Redis is lost, history in PostgreSQL remains intact. |
| Separate worker and beat | Beat only schedules, while the worker executes. Separate processes are easier to restart and scale, and a scheduler failure does not stop execution. |
| New container per worker task | aiohttp and database connections are bound to an event loop and cannot survive its shutdown. Each task creates a new container and closes resources before leaving the loop. |
| History pagination | One ticker accumulates about a million rows per year. Without pages the response would be too large in memory and time; pages bound the query and provide stable navigation. |
| Multi-stage Docker build | Dependencies are installed in a separate stage, and only the ready environment and code are copied into the runtime image. Build tools and cache do not reach the final image, so it is roughly 2.5–5 times smaller and contains less unnecessary content. |
| Separate test database | Tests write and delete data, so they use a separate `deribit_test` database. The working database is untouched, and the test database can be recreated and migrated freely. |
| Pragmatic layering | Layers are separated by responsibility, but the application layer still uses infrastructure contracts. This means fewer abstractions for the current size; strict ports-and-adapters would require additional interfaces. |
| Thin HTTP routes and Telegram handlers | A route or handler only receives an event, validates input, and calls the required use case. SQL and business rules are not mixed with HTTP/Telegram, so the code is easier to change and test. |
| Services orchestrate use cases | A service defines the order of steps and transaction boundaries, while normalization, validation, record construction, reporting, and rendering live in dedicated components. Each component can be understood and tested separately. |
| Repository handles SQL only | The repository executes queries and does not decide when to commit. The use case owns transaction boundaries, so several operations can be committed or rolled back together. |
| Container as the composition root | Dependencies are assembled in `Container` or `TelegramBotContainer`. Resources open at startup and close at shutdown, which simplifies replacement and testing. |
| Telegram bot | The bot provides a convenient interface to the same data and uses the existing query service. It does not call the exchange or duplicate SQL; pages can be navigated with buttons or by entering a page number. |
| Live tests are marked separately | Three tests verify the real transport and exchange response format, so they are not replaced with stubs. The `live` marker allows excluding them when there is no network or the exchange is temporarily unavailable. |
| Mocks/stubs only at boundaries | Tests replace only external boundaries: HTTP, Telegram, and the database. Business logic runs for real, so tests catch scenario errors rather than only isolated-class errors. |

### Layers and responsibilities

- `app/api` — HTTP presentation: routes, query parameters, dependency injection, and response schemas only. No SQL, HTTP clients, or business logic.
- `app/application` — use cases and policies: `PriceCollectorService` and `PriceQueryService` orchestrate, while normalization, validation, record factories, reporting, and rendering are separate components.
- `app/domain` — currently a minimal domain layer: only `IndexTicker`, with no rich domain model or domain services.
- `app/infrastructure` — external systems: Deribit client, SQLAlchemy/SQLModel, repository, and retry policy. External errors are translated into application errors at the boundary.
- `app/workers` — Celery, the collection task, and the runner that executes the use case in a separate event loop. The worker creates its own container and does not use FastAPI state.
- `app/bots/telegram` — a separate presentation layer: thin handlers, single-purpose actions, dedicated renderers, error guards and event logging, keyboards, and command parsing. The bot uses only `PriceQueryService`.

Actual dependency direction in the current monolith: HTTP and Telegram call use cases; use cases use the domain and infrastructure contracts; infrastructure depends on the domain because the SQLModel uses `IndexTicker`. There is no strict ports-and-adapters separation: the domain is still minimal, so pragmatic layering was chosen without extra interfaces. Worker and bot are separate composition roots that reuse use cases.

### Testing approach

- `tests/clients/test_deribit_client_contract.py` — three live tests against the real Deribit API. They verify transport, URL joining, JSON decoding, and compatibility with the current exchange response, so they are not replaced with stubs.
- `-m 'not live'` excludes these three tests for a stable local/CI run: 199 tests pass, 3 are deselected, coverage is 99%.
- A full `uv run pytest` includes live tests but depends on Deribit availability and may fail on a 502 or timeout.
- Application/API/Telegram tests use deterministic mocks/stubs at boundaries. Repository and API integration tests use a real PostgreSQL `deribit_test` database that is created and migrated automatically.
- The live-only `client.py:139` path (`return data`) is not covered by the non-live run; the `if __name__ == "__main__"` entrypoint guard is also not executed on import. This is why non-live coverage is 99%, not 100%.

## Limitations and assumptions

- Only public Deribit methods are used; no authorization is required.
- Only BTC/ETH are collected (`IndexTicker`).
- Transport retries live in the client; the task does not duplicate them, and a lost tick is compensated by the next Beat run.
- Timestamp is the time the application received the response, not exchange time.
- `estimated_delivery_price` is not stored.
- The Telegram bot is implemented; extended observability is out of the current scope.
- Publication to GitHub is performed by the repository owner.

## Project structure

```text
app/
├── api/                 # HTTP endpoints and FastAPI dependencies
├── application/         # use cases, validation, normalization, reporting
├── bots/
│   └── telegram/        # optional Telegram bot
│       ├── actions/     # command logic and callback routing
│       ├── core/        # container, context, bot factory, menu, transport
│       ├── exceptions/  # Telegram-layer errors
│       ├── guards/      # error handling and event logging
│       ├── handlers/    # thin Telegram event handlers
│       ├── keyboards/   # inline keyboards
│       ├── parsing/     # command and callback parsing
│       ├── rendering/   # HTML renderers
│       ├── schemas/     # BotReply
│       └── main.py      # polling, startup retries, graceful shutdown
├── core/                # settings, container, logging, exceptions
├── domain/              # IndexTicker
├── infrastructure/      # Deribit client, database, repository, retry
├── schemas/             # Pydantic request/response schemas
└── workers/             # Celery app, task, collection runtime
migrations/              # Alembic
tests/                   # unit/integration/live tests, including tests/bots/telegram
```
