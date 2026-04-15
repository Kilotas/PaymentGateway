import aio_pika
from faststream.rabbit import RabbitBroker, RabbitExchange, RabbitQueue
from faststream.rabbit.schemas import ExchangeType

from app.config import get_settings

broker = RabbitBroker(get_settings().RABBITMQ_URL)

# ── Exchanges ──────────────────────────────────────────────────────────────
payments_exchange = RabbitExchange(
    name="payments",
    type=ExchangeType.DIRECT,
    durable=True,
)

dlq_exchange = RabbitExchange(
    name="payments.dlq",
    type=ExchangeType.DIRECT,
    durable=True,
)

# ── Queues ─────────────────────────────────────────────────────────────────
payments_queue = RabbitQueue(
    name="payments.new",
    durable=True,
    routing_key="payments.new",
    arguments={
        "x-dead-letter-exchange": "payments.dlq",
        "x-dead-letter-routing-key": "payments.dead",
    },
)

dlq_queue = RabbitQueue(
    name="payments.dead",
    durable=True,
    routing_key="payments.dead",
)


async def declare_topology() -> None:
    """Declare DLQ exchange and queue before the main queue.

    RabbitMQ requires x-dead-letter-exchange to exist at queue declaration time.
    We use aio_pika directly to ensure correct declaration order.
    """
    connection = await aio_pika.connect_robust(get_settings().RABBITMQ_URL)
    async with connection:
        channel = await connection.channel()

        # 1. DLQ exchange first
        await channel.declare_exchange(
            "payments.dlq", aio_pika.ExchangeType.DIRECT, durable=True
        )
        # 2. DLQ queue
        await channel.declare_queue(
            "payments.dead", durable=True, arguments={"x-queue-type": "classic"}
        )
        await (await channel.declare_queue("payments.dead", durable=True)).bind(
            await channel.declare_exchange("payments.dlq", aio_pika.ExchangeType.DIRECT, durable=True),
            routing_key="payments.dead",
        )

        # 3. Main exchange
        await channel.declare_exchange(
            "payments", aio_pika.ExchangeType.DIRECT, durable=True
        )
        # 4. Main queue (now dlq exchange already exists)
        main_queue = await channel.declare_queue(
            "payments.new",
            durable=True,
            arguments={
                "x-dead-letter-exchange": "payments.dlq",
                "x-dead-letter-routing-key": "payments.dead",
            },
        )
        await main_queue.bind(
            await channel.declare_exchange("payments", aio_pika.ExchangeType.DIRECT, durable=True),
            routing_key="payments.new",
        )
