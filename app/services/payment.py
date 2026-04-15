import uuid
from uuid import UUID

from app.models.outbox import OutboxEvent
from app.models.payment import Payment, PaymentStatus
from app.schemas.payment import PaymentCreate
from app.uow.interfaces import AbstractUnitOfWork


class PaymentService:
    def __init__(self, uow: AbstractUnitOfWork) -> None:
        self._uow = uow

    async def create_payment(
        self, data: PaymentCreate, idempotency_key: str
    ) -> Payment:
        async with self._uow:
            # Idempotency: return existing payment if key already used
            existing = await self._uow.payments.get_by_idempotency_key(idempotency_key)
            if existing:
                return existing

            payment = Payment(
                id=uuid.uuid4(),
                amount=data.amount,
                currency=data.currency,
                description=data.description,
                metadata_=data.metadata,
                webhook_url=str(data.webhook_url),
                idempotency_key=idempotency_key,
                status=PaymentStatus.PENDING,
            )
            payment = await self._uow.payments.add(payment)

            # Create outbox event in the same transaction (Outbox pattern)
            outbox_event = OutboxEvent(
                event_type="payment.created",
                payload={
                    "payment_id": str(payment.id),
                    "amount": str(payment.amount),
                    "currency": payment.currency.value,
                    "description": payment.description,
                    "webhook_url": payment.webhook_url,
                },
            )
            await self._uow.outbox.add(outbox_event)

        return payment

    async def get_payment(self, payment_id: UUID) -> Payment | None:
        async with self._uow:
            return await self._uow.payments.get_by_id(payment_id)
