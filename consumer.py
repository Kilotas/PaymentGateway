"""Entry point for the consumer process.

Runs two concurrent tasks:
  1. Outbox publisher — polls DB and publishes events to RabbitMQ.
  2. FastStream broker — consumes messages and processes payments.
"""
import asyncio
import logging

from faststream import FastStream

from app.broker import broker, declare_topology
from app.worker import consumer  # noqa: F401 — registers @broker.subscriber
from app.worker.outbox_publisher import run_outbox_publisher

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)

fs_app = FastStream(broker)


async def main() -> None:
    # Declare DLQ exchange/queue before FastStream starts (ordering matters in RabbitMQ)
    await declare_topology()

    outbox_task = asyncio.create_task(run_outbox_publisher())
    try:
        await fs_app.run()
    finally:
        outbox_task.cancel()
        try:
            await outbox_task
        except asyncio.CancelledError:
            pass


if __name__ == "__main__":
    asyncio.run(main())
