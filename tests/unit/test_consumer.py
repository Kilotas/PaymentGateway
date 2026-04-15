import uuid
from unittest.mock import AsyncMock, patch

import pytest

from app.core.exceptions import InvalidPaymentMessageError, PaymentProcessingError
from app.models.payment import PaymentStatus
from app.worker.consumer import PaymentMessage, PaymentProcessor, _parse_message


VALID_MSG = {
    "payment_id": str(uuid.uuid4()),
    "webhook_url": "http://example.com/webhook",
    "amount": "100.00",
    "currency": "RUB",
}


class TestParseMessage:
    def test_parses_valid_message(self):
        result = _parse_message(VALID_MSG)

        assert isinstance(result, PaymentMessage)
        assert str(result.payment_id) == VALID_MSG["payment_id"]

    def test_raises_on_missing_payment_id(self):
        with pytest.raises(InvalidPaymentMessageError):
            _parse_message({"webhook_url": "http://example.com"})

    def test_raises_on_invalid_uuid(self):
        with pytest.raises(InvalidPaymentMessageError):
            _parse_message({**VALID_MSG, "payment_id": "not-a-uuid"})

    def test_uses_defaults_for_optional_fields(self):
        result = _parse_message({"payment_id": VALID_MSG["payment_id"]})

        assert result.webhook_url == ""
        assert result.amount == "0"
        assert result.currency == ""


class TestPaymentProcessor:
    async def test_gateway_returns_succeeded_on_success(self):
        processor = PaymentProcessor()
        payment_id = uuid.uuid4()

        with patch("random.random", return_value=0.0):  # 0.0 < 0.9 → success
            with patch("asyncio.sleep", new_callable=AsyncMock):
                status = await processor._emulate_gateway(payment_id)

        assert status == PaymentStatus.SUCCEEDED

    async def test_gateway_raises_on_failure(self):
        processor = PaymentProcessor()
        payment_id = uuid.uuid4()

        with patch("random.random", return_value=0.95):  # 0.95 >= 0.9 → fail
            with patch("asyncio.sleep", new_callable=AsyncMock):
                with pytest.raises(PaymentProcessingError) as exc_info:
                    await processor._emulate_gateway(payment_id)

        assert exc_info.value.payment_id == payment_id

    async def test_run_calls_all_steps_in_order(self):
        processor = PaymentProcessor()
        msg = PaymentMessage(
            payment_id=uuid.uuid4(),
            webhook_url="http://example.com/webhook",
            amount="100.00",
            currency="RUB",
        )
        call_order = []

        async def fake_gateway(pid):
            call_order.append("gateway")
            return PaymentStatus.SUCCEEDED

        async def fake_persist(pid, status):
            call_order.append("persist")

        async def fake_webhook(**kwargs):
            call_order.append("webhook")

        processor._emulate_gateway = fake_gateway
        processor._persist_status = fake_persist

        with patch("app.worker.consumer.send_webhook", side_effect=fake_webhook):
            await processor.run(msg)

        assert call_order == ["gateway", "persist", "webhook"]
