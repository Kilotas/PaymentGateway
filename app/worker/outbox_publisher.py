import asyncio
import logging

from app.broker import broker, payments_exchange, payments_queue
from app.config import get_settings
from app.core.exceptions import OutboxPublishError
from app.database import async_session_factory
from app.repositories.outbox import OutboxRepository

logger = logging.getLogger(__name__)


async def publish_pending_events() -> None:
    """Read unpublished outbox events and publish them to RabbitMQ."""
    async with async_session_factory() as session:
        repo = OutboxRepository(session)
        events = await repo.get_unpublished()

        for event in events:
            try:
                await broker.publish(
                    event.payload,
                    exchange=payments_exchange,
                    routing_key=payments_queue.routing_key,
                )
                await repo.mark_published(event.id)
                await session.commit()
                logger.info("Published outbox event: %s type=%s", event.id, event.event_type)
            except Exception as exc:
                await repo.increment_attempts(event.id)
                await session.commit()
                raise OutboxPublishError(event.id, str(exc)) from exc


async def run_outbox_publisher() -> None:
    """Periodically flush the outbox until cancelled."""
    logger.info("Outbox publisher started (interval=%.1fs)", get_settings().OUTBOX_POLL_INTERVAL)
    while True:
        try:
            await publish_pending_events()
        except OutboxPublishError as exc:
            logger.error("Outbox publish error: %s", exc)
        await asyncio.sleep(get_settings().OUTBOX_POLL_INTERVAL)
