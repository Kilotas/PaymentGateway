import asyncio
import logging
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from faststream.rabbit import RabbitMessage

from app.broker import broker, dlq_exchange, dlq_queue, payments_exchange, payments_queue
from app.config import get_settings
from app.core.exceptions import InvalidPaymentMessageError, PaymentProcessingError
from app.database import async_session_factory
from app.models.payment import PaymentStatus
from app.repositories.payment import PaymentRepository
from app.worker.webhook import send_webhook

logger = logging.getLogger(__name__)


@dataclass
class PaymentMessage:
    payment_id: UUID
    webhook_url: str
    amount: str
    currency: str


class PaymentProcessor:
    async def run(self, msg: PaymentMessage) -> None:
        status = await self._emulate_gateway(msg.payment_id)
        await self._persist_status(msg.payment_id, status)
        await send_webhook(
            webhook_url=msg.webhook_url,
            payment_id=msg.payment_id,
            status=status.value,
            amount=msg.amount,
            currency=msg.currency,
        )

    async def _emulate_gateway(self, payment_id: UUID) -> PaymentStatus:
        delay = random.uniform(
            get_settings().PAYMENT_PROCESSING_MIN_DELAY,
            get_settings().PAYMENT_PROCESSING_MAX_DELAY,
        )
        await asyncio.sleep(delay)

        if random.random() >= get_settings().PAYMENT_SUCCESS_RATE:
            raise PaymentProcessingError(payment_id, "Gateway declined the payment")

        logger.info("Gateway approved: payment_id=%s", payment_id)
        return PaymentStatus.SUCCEEDED

    async def _persist_status(self, payment_id: UUID, status: PaymentStatus) -> None:
        async with async_session_factory() as session:
            repo = PaymentRepository(session)
            payment = await repo.get_by_id(payment_id)
            if payment:
                payment.status = status
                payment.processed_at = datetime.now(timezone.utc)
                await session.commit()


def _parse_message(msg: dict) -> PaymentMessage:
    try:
        return PaymentMessage(
            payment_id=UUID(msg["payment_id"]),
            webhook_url=msg.get("webhook_url", ""),
            amount=msg.get("amount", "0"),
            currency=msg.get("currency", ""),
        )
    except (KeyError, ValueError, AttributeError) as exc:
        raise InvalidPaymentMessageError(msg) from exc


async def _retry(msg: dict, attempt: int) -> None:
    """Republish message back to the main queue with incremented retry counter."""
    delay = get_settings().WEBHOOK_RETRY_BASE_DELAY * (2 ** (attempt - 1))
    await asyncio.sleep(delay)
    await broker.publish(
        msg,
        exchange=payments_exchange,
        routing_key=payments_queue.routing_key,
        headers={"x-retry-count": attempt},
    )
    logger.warning(
        "Scheduled retry: payment_id=%s attempt=%d delay=%.1fs",
        msg.get("payment_id"), attempt, delay,
    )


async def _send_to_dlq(msg: dict, attempt: int, reason: str) -> None:
    await broker.publish(
        msg,
        exchange=dlq_exchange,
        routing_key=dlq_queue.routing_key,
        headers={"x-retry-count": attempt, "x-fail-reason": reason},
    )
    logger.error(
        "Payment moved to DLQ: payment_id=%s attempt=%d reason=%s",
        msg.get("payment_id"), attempt, reason,
    )


@broker.subscriber(payments_queue, payments_exchange)
async def handle_payment(msg: dict, message: RabbitMessage) -> None:
    try:
        parsed = _parse_message(msg)
    except InvalidPaymentMessageError as exc:
        logger.error("Discarding unparseable message: %s", exc)
        await message.ack()
        return

    headers = message.headers or {}
    attempt: int = int(headers.get("x-retry-count", 0)) + 1

    logger.info("Received payment: payment_id=%s attempt=%d", parsed.payment_id, attempt)

    try:
        await PaymentProcessor().run(parsed)
        await message.ack()
    except Exception as exc:
        logger.error(
            "Processing failed: payment_id=%s attempt=%d error=%s",
            parsed.payment_id, attempt, exc,
        )
        await message.ack()  # always ack — routing is our responsibility
        if attempt >= get_settings().WEBHOOK_MAX_RETRIES:
            await _send_to_dlq(msg, attempt, str(exc))
        else:
            await _retry(msg, attempt)
