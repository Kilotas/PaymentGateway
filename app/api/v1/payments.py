from uuid import UUID

from fastapi import APIRouter, Depends, Header, status

from app.api.deps import get_uow
from app.core.exceptions import PaymentNotFoundError
from app.core.security import verify_api_key
from app.schemas.payment import PaymentCreate, PaymentResponse
from app.services.payment import PaymentService
from app.uow.interfaces import AbstractUnitOfWork

router = APIRouter(prefix="/payments", tags=["payments"])


@router.post(
    "",
    response_model=PaymentResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_api_key)],
)
async def create_payment(
    data: PaymentCreate,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    uow: AbstractUnitOfWork = Depends(get_uow),
) -> PaymentResponse:
    service = PaymentService(uow)
    payment = await service.create_payment(data, idempotency_key)
    return PaymentResponse.model_validate(payment)


@router.get(
    "/{payment_id}",
    response_model=PaymentResponse,
    dependencies=[Depends(verify_api_key)],
)
async def get_payment(
    payment_id: UUID,
    uow: AbstractUnitOfWork = Depends(get_uow),
) -> PaymentResponse:
    service = PaymentService(uow)
    payment = await service.get_payment(payment_id)
    if not payment:
        raise PaymentNotFoundError(payment_id)
    return PaymentResponse.model_validate(payment)
