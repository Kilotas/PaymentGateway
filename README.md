# Payment Gateway

Асинхронный микросервис для обработки платежей на FastAPI + RabbitMQ + PostgreSQL.

## Стек

- **FastAPI** + **Pydantic v2** — REST API
- **SQLAlchemy 2.0** (async) + **asyncpg** — работа с БД
- **PostgreSQL** — хранилище платежей и Outbox событий
- **RabbitMQ** + **FastStream** — брокер сообщений
- **Alembic** — миграции
- **Docker** + **docker-compose** — окружение

## Архитектура

```
POST /api/v1/payments
        │
        ▼
PaymentService
┌────────────────────────────────────┐
│  INSERT payments   (status=pending)│  ← одна транзакция
│  INSERT outbox_events              │
└────────────────────────────────────┘
        │
        ▼
OutboxPublisher (каждые 5 сек)
→ publish → RabbitMQ [payments.new]
        │
        ▼
Consumer
├── эмуляция шлюза (2-5 сек, 90% успех)
├── UPDATE payments SET status=succeeded/failed
└── POST webhook_url {payment_id, status, amount, currency}
        │
        └── при ошибке: retry x3 с задержкой 1s → 2s → DLQ
```

**Паттерны:** Repository, Service, Unit of Work, Outbox, Idempotency Key, Dead Letter Queue.

## Быстрый старт

```bash
# Клонировать репозиторий
git clone https://github.com/Kilotas/PaymentGateway.git
cd PaymentGateway

# Запустить все сервисы
docker compose up -d

# Проверить что всё поднялось
docker compose ps
```

> Порты: API — `8000`, RabbitMQ Management UI — `15672`, PostgreSQL — `5434`

## API

Все запросы требуют заголовок `X-API-Key: secret-api-key`.

### Создать платёж

```bash
curl -X POST http://localhost:8000/api/v1/payments \
  -H "Content-Type: application/json" \
  -H "X-API-Key: secret-api-key" \
  -H "Idempotency-Key: unique-key-123" \
  -d '{
    "amount": "150.00",
    "currency": "RUB",
    "description": "Оплата заказа #123",
    "webhook_url": "https://your-service.com/webhook"
  }'
```

**Ответ 202:**
```json
{
  "id": "11370b4b-d068-4c3a-ae7c-46b8237854a5",
  "amount": "150.0000",
  "currency": "RUB",
  "description": "Оплата заказа #123",
  "status": "pending",
  "idempotency_key": "unique-key-123",
  "webhook_url": "https://your-service.com/webhook",
  "created_at": "2026-04-15T08:26:32.018160Z",
  "processed_at": null
}
```

### Получить статус платежа

```bash
curl http://localhost:8000/api/v1/payments/11370b4b-d068-4c3a-ae7c-46b8237854a5 \
  -H "X-API-Key: secret-api-key"
```

**Ответ 200 (после обработки):**
```json
{
  "id": "11370b4b-d068-4c3a-ae7c-46b8237854a5",
  "status": "succeeded",
  "processed_at": "2026-04-15T08:28:47.979312Z"
}
```

### Webhook уведомление

После обработки сервис отправляет `POST` на `webhook_url`:

```json
{
  "payment_id": "11370b4b-d068-4c3a-ae7c-46b8237854a5",
  "status": "succeeded",
  "amount": "150.0000",
  "currency": "RUB"
}
```

## Переменные окружения

| Переменная | Значение по умолчанию | Описание |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@db:5432/payments_db` | Подключение к БД |
| `RABBITMQ_URL` | `amqp://guest:guest@rabbitmq:5672/` | Подключение к RabbitMQ |
| `API_KEY` | `secret-api-key` | Статический ключ аутентификации |
| `PAYMENT_SUCCESS_RATE` | `0.9` | Вероятность успешной обработки (0.0–1.0) |
| `WEBHOOK_MAX_RETRIES` | `3` | Максимум попыток доставки webhook |
| `OUTBOX_POLL_INTERVAL` | `5.0` | Интервал опроса Outbox (секунды) |

## Запуск тестов

```bash
# Локально
pip install pytest pytest-asyncio
pytest tests/ -v

# Внутри контейнера
docker compose exec api python -m pytest tests/ -v
```

## RabbitMQ Management UI

Доступен по адресу `http://localhost:15672` (логин: `guest`, пароль: `guest`).

Очереди:
- `payments.new` — основная очередь обработки
- `payments.dead` — Dead Letter Queue (сообщения после 3 неудачных попыток)
