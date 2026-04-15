from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.payment import Payment
from app.repositories.interfaces import AbstractPaymentRepository


class PaymentRepository(AbstractPaymentRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, id: UUID) -> Payment | None:
        result = await self._session.execute(select(Payment).where(Payment.id == id))
        return result.scalar_one_or_none()

    async def get_by_idempotency_key(self, key: str) -> Payment | None:
        result = await self._session.execute(
            select(Payment).where(Payment.idempotency_key == key)
        )
        return result.scalar_one_or_none()

    async def add(self, entity: Payment) -> Payment:
        self._session.add(entity)
        await self._session.flush()
        await self._session.refresh(entity)
        return entity
