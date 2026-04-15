import pytest

from app.models.payment import PaymentStatus
from app.services.payment import PaymentService
from tests.conftest import FakeUnitOfWork, make_payment, make_payment_create


class TestCreatePayment:
    async def test_creates_new_payment(self, uow):
        service = PaymentService(uow)
        data = make_payment_create()

        payment = await service.create_payment(data, idempotency_key="unique-key")

        assert payment.idempotency_key == "unique-key"
        assert payment.status == PaymentStatus.PENDING
        assert uow.committed is True

    async def test_saves_outbox_event_on_create(self, uow):
        service = PaymentService(uow)
        data = make_payment_create()

        await service.create_payment(data, idempotency_key="unique-key")

        assert len(uow.outbox.added) == 1
        assert uow.outbox.added[0].event_type == "payment.created"

    async def test_outbox_payload_contains_payment_id(self, uow):
        service = PaymentService(uow)
        data = make_payment_create()

        payment = await service.create_payment(data, idempotency_key="unique-key")

        payload = uow.outbox.added[0].payload
        assert payload["payment_id"] == str(payment.id)

    async def test_returns_existing_payment_on_duplicate_idempotency_key(self):
        existing = make_payment(idempotency_key="same-key")
        uow = FakeUnitOfWork(existing_payment=existing)
        service = PaymentService(uow)
        data = make_payment_create()

        result = await service.create_payment(data, idempotency_key="same-key")

        assert result.id == existing.id

    async def test_does_not_create_outbox_event_on_duplicate_key(self):
        existing = make_payment(idempotency_key="same-key")
        uow = FakeUnitOfWork(existing_payment=existing)
        service = PaymentService(uow)

        await service.create_payment(make_payment_create(), idempotency_key="same-key")

        assert len(uow.outbox.added) == 0


class TestGetPayment:
    async def test_returns_payment_when_found(self):
        existing = make_payment()
        uow = FakeUnitOfWork(existing_payment=existing)
        service = PaymentService(uow)

        result = await service.get_payment(existing.id)

        assert result is not None
        assert result.id == existing.id

    async def test_returns_none_when_not_found(self, uow):
        import uuid
        service = PaymentService(uow)

        result = await service.get_payment(uuid.uuid4())

        assert result is None
