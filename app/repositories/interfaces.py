from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar
from uuid import UUID

ModelT = TypeVar("ModelT")


class AbstractRepository(ABC, Generic[ModelT]):
    @abstractmethod
    async def get_by_id(self, id: UUID) -> ModelT | None:
        raise NotImplementedError

    @abstractmethod
    async def add(self, entity: ModelT) -> ModelT:
        raise NotImplementedError


class AbstractPaymentRepository(AbstractRepository["Payment"]):  # type: ignore[name-defined]
    @abstractmethod
    async def get_by_idempotency_key(self, key: str) -> "Payment | None":  # type: ignore[name-defined]
        raise NotImplementedError


class AbstractOutboxRepository(AbstractRepository["OutboxEvent"]):  # type: ignore[name-defined]
    @abstractmethod
    async def get_unpublished(self, limit: int = 100) -> list["OutboxEvent"]:  # type: ignore[name-defined]
        raise NotImplementedError

    @abstractmethod
    async def mark_published(self, event_id: UUID) -> None:
        raise NotImplementedError

    @abstractmethod
    async def increment_attempts(self, event_id: UUID) -> None:
        raise NotImplementedError
