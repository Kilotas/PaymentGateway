import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, HttpUrl, field_validator

from app.core.constants import PAYMENT_AMOUNT_SCALE, PAYMENT_DESCRIPTION_MAX_LEN
from app.models.payment import Currency, PaymentStatus


class PaymentCreate(BaseModel):
    amount: Decimal = Field(..., gt=0, decimal_places=PAYMENT_AMOUNT_SCALE, description="Payment amount")
    currency: Currency
    description: str = Field(..., min_length=1, max_length=PAYMENT_DESCRIPTION_MAX_LEN)
    metadata: dict[str, Any] | None = Field(default=None)
    webhook_url: HttpUrl

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("Amount must be positive")
        return v


class PaymentResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    amount: Decimal
    currency: Currency
    description: str
    metadata: dict[str, Any] | None = Field(default=None, alias="metadata_")
    status: PaymentStatus
    idempotency_key: str
    webhook_url: str
    created_at: datetime
    processed_at: datetime | None = None

    model_config = {"from_attributes": True, "populate_by_name": True}
