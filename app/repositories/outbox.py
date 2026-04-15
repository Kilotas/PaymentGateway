from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import OUTBOX_UNPUBLISHED_FETCH_LIMIT
from app.models.outbox import OutboxEvent
from app.repositories.interfaces import AbstractOutboxRepository


class OutboxRepository(AbstractOutboxRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, id: UUID) -> OutboxEvent | None:
        result = await self._session.execute(
            select(OutboxEvent).where(OutboxEvent.id == id)
        )
        return result.scalar_one_or_none()

    async def add(self, entity: OutboxEvent) -> OutboxEvent:
        self._session.add(entity)
        await self._session.flush()
        await self._session.refresh(entity)
        return entity

    async def get_unpublished(self, limit: int = OUTBOX_UNPUBLISHED_FETCH_LIMIT) -> list[OutboxEvent]:
        result = await self._session.execute(
            select(OutboxEvent)
            .where(OutboxEvent.published == False)
            .order_by(OutboxEvent.created_at)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def mark_published(self, event_id: UUID) -> None:
        await self._session.execute(
            update(OutboxEvent)
            .where(OutboxEvent.id == event_id)
            .values(published=True, published_at=datetime.now(timezone.utc))
        )

    async def increment_attempts(self, event_id: UUID) -> None:
        event = await self.get_by_id(event_id)
        if event:
            event.attempts += 1
