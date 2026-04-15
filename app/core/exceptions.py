from uuid import UUID


class PaymentGatewayError(Exception):
    """Base exception for all domain errors."""


class PaymentNotFoundError(PaymentGatewayError):
    def __init__(self, payment_id: UUID) -> None:
        self.payment_id = payment_id
        super().__init__(f"Payment {payment_id} not found")


class InvalidPaymentMessageError(PaymentGatewayError):
    def __init__(self, raw: dict) -> None:
        self.raw = raw
        super().__init__(f"Cannot parse payment message: {raw}")


class PaymentProcessingError(PaymentGatewayError):
    def __init__(self, payment_id: UUID, reason: str) -> None:
        self.payment_id = payment_id
        self.reason = reason
        super().__init__(f"Gateway error for payment {payment_id}: {reason}")


class WebhookDeliveryError(PaymentGatewayError):
    def __init__(self, payment_id: UUID, attempts: int) -> None:
        self.payment_id = payment_id
        self.attempts = attempts
        super().__init__(f"Webhook delivery failed after {attempts} attempts for payment {payment_id}")


class OutboxPublishError(PaymentGatewayError):
    def __init__(self, event_id: UUID, reason: str) -> None:
        self.event_id = event_id
        self.reason = reason
        super().__init__(f"Failed to publish outbox event {event_id}: {reason}")
