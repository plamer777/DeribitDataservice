[English](README.md) | [Русский](README.ru.md)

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
docker compose up --build     # без Telegram bot
```

С ботом:

```bash
# в .env заполнить TELEGRAM_BOT_TOKEN
docker compose --profile telegram up --build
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
| `TELEGRAM_POLLING_TIMEOUT_SECONDS` | Таймаут ожидания сообщений | `30` |
| `TELEGRAM_STARTUP_ATTEMPTS` | Количество попыток запуска бота | `3` |
| `TELEGRAM_STARTUP_RETRY_DELAY_SECONDS` | Пауза между попытками запуска | `5` |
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
работает без токена. Профиль — явное включение бота: если он включён без
`TELEGRAM_BOT_TOKEN`, бот пишет error и завершается с кодом 1. У сервиса
`restart: "no"`, поэтому restart-loop не возникает; после заполнения токена
контейнер нужно запустить снова. При временной сетевой ошибке бот делает
3 попытки запуска с паузой 5 секунд, после чего завершается с кодом 1.

Команды:

| Команда | Назначение |
|---|---|
| `/start` | приветствие и кнопки тикеров |
| `/help` | справка и форматы дат |
| `/latest [ticker]` | последняя цена по тикеру; без аргумента — кнопки |
| `/prices [ticker] [page]` | все сохранённые данные по тикеру; ручной номер страницы или кнопки `◀/▶` |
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
| `public/get_index_price` | По заданию нужна именно индексная цена, а не цена последней сделки или конкретного контракта. Индексная цена рассчитывается по данным нескольких бирж и лучше подходит для исторического ряда. |
| Публичный API без авторизации | Метод биржи публичный, поэтому ключи не нужны. Это упрощает запуск и не создаёт риска утечки приватных ключей; приложение не запрашивает баланс, позиции или торговые операции. |
| HTTP-опрос раз в минуту | Данные нужны раз в минуту, поэтому постоянное соединение через WebSocket не даёт выигрыша. HTTP-запрос проще контролировать, повторять и диагностировать при сбоях. |
| `aiohttp` | Клиент асинхронный и работает в том же цикле событий, что API и worker, поэтому не блокирует остальную обработку. Сессия создаётся при старте контейнера и закрывается при остановке. |
| Клиент возвращает сырой ответ | Клиент отвечает только за сеть и разбор JSON, а проверка структуры и смысла ответа находится в слое сценариев. Так клиент не зависит от бизнес-правил, а ошибки формата обрабатываются в одном месте. |
| Политика повторов передаётся явно | Без переданной политики запрос выполняется один раз, без скрытых повторных обращений к бирже. Повторы включаются только в точке сборки, где задан их бюджет и задержка. |
| `Decimal` и `NUMERIC(28,12)` | Двоичная дробь не может точно представить многие десятичные цены. `Decimal` в коде и `NUMERIC` в базе сохраняют точность, что важно для финансовых значений и сравнений. |
| UNIX seconds | Формат времени требуется заданием и достаточен для минутного интервала. Целое число удобно хранить, сравнивать, индексировать и передавать в API. |
| Время фиксирует приложение | Deribit не возвращает время измерения в ответе, поэтому сохраняется момент получения ответа приложением. Это время сервиса, а не биржи, и это явно указано в документации. |
| Идемпотентная вставка | Уникальный ключ из тикера и времени не даёт создать дубль. При повторном запуске сохраняется первая запись, поэтому повторная задача не портит историю. |
| Worker и Beat отдельно | Beat только создаёт расписание, а worker выполняет задачи. Разные процессы проще перезапускать и масштабировать, а ошибки планировщика не останавливают выполнение. |
| Новый контейнер на каждую задачу worker | Соединения aiohttp и базы данных привязаны к циклу событий и не могут пережить его завершение. Поэтому задача создаёт новый контейнер, а старые ресурсы закрываются до выхода из цикла. |
| Пагинация истории | За год на один тикер накапливается около миллиона строк. Без страниц ответ был бы слишком большим по памяти и времени; страницы ограничивают выборку и дают стабильную навигацию. |
| Многоэтапная сборка Docker | Зависимости ставятся в отдельном этапе, а в образ для запуска копируется только готовое окружение и код. Инструменты сборки и кеш не попадают в итоговый образ, поэтому он меньше примерно в 2.5–5 раз и содержит меньше лишнего. |
| Отдельная тестовая база | Тесты записывают и удаляют данные, поэтому используют отдельную базу `deribit_test`. Рабочая база не затрагивается, а тестовую можно свободно пересоздавать и мигрировать. |
| Прагматичное разделение на слои | Слои разделены по ответственности, но слой сценариев пока использует инфраструктурные контракты. Для текущего размера проекта это меньше лишних абстракций; строгое разделение по принципу «порты и адаптеры» потребовало бы дополнительных интерфейсов. |
| Тонкие HTTP-маршруты и обработчики Telegram | Маршрут или обработчик только принимает событие, проверяет вход и вызывает нужный сценарий. SQL и бизнес-правила не смешиваются с HTTP или Telegram, поэтому код проще менять и тестировать. |
| Сервисы управляют сценарием | Сервис задаёт порядок шагов и границы транзакций, а нормализация, проверка, создание записи, отчёты и форматирование вынесены в отдельные компоненты. Каждый компонент можно понять и проверить отдельно. |
| Репозиторий отвечает только за SQL | Репозиторий выполняет запросы и не решает, когда делать commit. Границы транзакций задаёт сценарий, поэтому несколько операций можно объединить или откатить целиком. |
| Контейнер как единая точка сборки | Все зависимости собираются в `Container` или `TelegramBotContainer`. Ресурсы открываются при старте и закрываются при остановке, поэтому заменять реализации и писать тесты проще. |
| Telegram bot | Бот даёт удобный интерфейс к тем же данным и использует готовый сервис чтения. Он не обращается к бирже и не дублирует SQL; страницы можно листать кнопками или указать номер вручную. |
| Live-тесты отделены маркером | Три теста проверяют настоящий транспорт и формат ответа биржи, поэтому не заменяются заглушками. Маркер `live` позволяет исключить их, когда сети нет или биржа временно недоступна. |
| Подмена только на границах | В тестах подменяются только внешние границы: HTTP, Telegram и база данных. Бизнес-логика выполняется по-настоящему, поэтому тесты ловят ошибки в сценариях, а не только в изолированных классах. |

### Как устроены слои и ответственность

- `app/api` — слой HTTP-представления: только маршруты, параметры запроса, получение зависимостей и возврат схем. SQL, HTTP-клиенты и бизнес-логика здесь отсутствуют.
- `app/application` — сценарии и правила: `PriceCollectorService` и `PriceQueryService` управляют порядком действий, а нормализация, проверка, создание записей, отчёты и форматирование вынесены в отдельные компоненты.
- `app/domain` — пока минимальный слой предметной области: только `IndexTicker`, без богатой модели и собственных сервисов.
- `app/infrastructure` — работа с внешними системами: клиент Deribit, SQLAlchemy/SQLModel, репозиторий и политика повторов. Ошибки внешних систем переводятся в понятные ошибки приложения на границе.
- `app/workers` — Celery, задача сбора и запуск сценария в отдельном цикле событий. Worker создаёт собственный контейнер, не использует состояние FastAPI и не дублирует повторы клиента.
- `app/bots/telegram` — отдельный слой представления для Telegram: тонкие обработчики, действия с одной операцией, отдельные средства вывода, защитные обёртки и логирование, клавиатуры и разбор команд. Бот использует только сервис чтения, не обращается к Deribit и не содержит SQL.

Фактическое направление зависимостей в текущем монолите: HTTP и Telegram вызывают сценарии; сценарии используют предметную область и инфраструктурные контракты; инфраструктура зависит от предметной области, потому что модель использует `IndexTicker`. Строгого разделения по принципу «порты и адаптеры» нет: предметная область пока минимальна, поэтому выбрана прагматичная слоистость без лишних интерфейсов. Worker и бот — отдельные точки сборки зависимостей, которые переиспользуют сценарии.

### Тестирование: что и почему

- `tests/clients/test_deribit_client_contract.py` — три live-теста против настоящего API Deribit. Они проверяют транспорт, соединение URL, разбор JSON и совместимость с текущим ответом биржи, поэтому не заменяются заглушками.
- `-m 'not live'` исключает эти три теста для стабильного локального и CI-прогона: 199 тестов проходят, 3 исключены, покрытие 99%.
- Полный `uv run pytest` включает live-тесты, но зависит от доступности Deribit и может падать при ошибке 502 или таймауте.
- Тесты сценариев, API и Telegram используют детерминированные заглушки только на границах. Тесты репозитория и API работают с настоящей PostgreSQL `deribit_test`, которая создаётся и мигрируется автоматически.
- Путь `client.py:139` (`return data`) покрывается только live-тестами, а условие `if __name__ == "__main__"` не выполняется при импорте. Поэтому в прогоне без live-тестов покрытие 99%, а не 100%.

## Ограничения и допущения

- Только публичные методы Deribit, авторизация не нужна.
- Собираются только BTC/ETH (`IndexTicker`).
- Retry транспорта — в клиенте; task не дублирует retry, потеря одного тика
  компенсируется следующим запуском Beat.
- Timestamp — время получения ответа приложением, не биржевое.
- `estimated_delivery_price` не сохраняется.
- Telegram bot реализован; расширенная наблюдаемость — вне текущего этапа.
- Публикация в GitHub выполняется владельцем репозитория.

## Структура проекта

```text
app/
├── api/                 # HTTP endpoints и FastAPI dependencies
├── application/         # use cases, validation, normalization, reporting
├── bots/
│   └── telegram/        # опциональный Telegram bot
│       ├── actions/     # логика команд и callback-маршрутизация
│       ├── core/        # container, context, bot factory, menu, transport
│       ├── exceptions/  # ошибки Telegram-слоя
│       ├── guards/      # обработка ошибок и логирование событий
│       ├── handlers/    # тонкие обработчики событий Telegram
│       ├── keyboards/   # inline-клавиатуры
│       ├── parsing/     # разбор команд и callback data
│       ├── rendering/   # HTML-рендереры
│       ├── schemas/     # BotReply
│       └── main.py      # polling, retry запуска, graceful shutdown
├── core/                # settings, container, logging, exceptions
├── domain/              # IndexTicker
├── infrastructure/      # Deribit client, БД, repository, retry
├── schemas/             # Pydantic request/response schemas
└── workers/             # Celery app, task, collection runtime
migrations/              # Alembic
tests/                   # unit/integration/live тесты, включая tests/bots/telegram
```
