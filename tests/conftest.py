import uuid
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.payment import Currency, Payment, PaymentStatus
from app.schemas.payment import PaymentCreate


# ── Helpers ────────────────────────────────────────────────────────────────

def make_payment(
    *,
    status: PaymentStatus = PaymentStatus.PENDING,
    idempotency_key: str = "test-key-1",
) -> Payment:
    payment = Payment(
        id=uuid.uuid4(),
        amount=Decimal("100.00"),
        currency=Currency.RUB,
        description="Test payment",
        metadata_=None,
        webhook_url="http://example.com/webhook",
        idempotency_key=idempotency_key,
        status=status,
    )
    return payment


def make_payment_create(**kwargs) -> PaymentCreate:
    defaults = dict(
        amount=Decimal("100.00"),
        currency=Currency.RUB,
        description="Test payment",
        metadata=None,
        webhook_url="http://example.com/webhook",
    )
    defaults.update(kwargs)
    return PaymentCreate(**defaults)


# ── UoW mock ───────────────────────────────────────────────────────────────

class FakePaymentRepository:
    def __init__(self, existing: Payment | None = None) -> None:
        self._storage: dict = {}
        self._idempotency_index: dict = {}
        if existing:
            self._storage[existing.id] = existing
            self._idempotency_index[existing.idempotency_key] = existing

    async def get_by_id(self, id):
        return self._storage.get(id)

    async def get_by_idempotency_key(self, key):
        return self._idempotency_index.get(key)

    async def add(self, entity):
        self._storage[entity.id] = entity
        self._idempotency_index[entity.idempotency_key] = entity
        return entity


class FakeOutboxRepository:
    def __init__(self) -> None:
        self.added = []

    async def get_by_id(self, id):
        return None

    async def add(self, entity):
        self.added.append(entity)
        return entity

    async def get_unpublished(self, limit=100):
        return []

    async def mark_published(self, event_id):
        pass

    async def increment_attempts(self, event_id):
        pass


class FakeUnitOfWork:
    def __init__(self, existing_payment: Payment | None = None) -> None:
        self.payments = FakePaymentRepository(existing_payment)
        self.outbox = FakeOutboxRepository()
        self.committed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if exc_type is None:
            await self.commit()

    async def commit(self):
        self.committed = True

    async def rollback(self):
        pass


# ── Fixtures ───────────────────────────────────────────────────────────────

@pytest.fixture
def uow():
    return FakeUnitOfWork()


@pytest.fixture
def payment():
    return make_payment()


@pytest.fixture
def payment_create():
    return make_payment_create()
