from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.v1.payments import router as payments_router
from app.broker import broker
from app.core.exceptions import PaymentGatewayError, PaymentNotFoundError


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    await broker.connect()
    yield
    await broker.close()


app = FastAPI(
    title="Payment Gateway",
    description="Async payment processing microservice",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(payments_router, prefix="/api/v1")


@app.exception_handler(PaymentNotFoundError)
async def payment_not_found_handler(request: Request, exc: PaymentNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(PaymentGatewayError)
async def payment_gateway_error_handler(request: Request, exc: PaymentGatewayError) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": str(exc)})


@app.get("/health", tags=["health"])
async def health_check() -> dict:
    return {"status": "ok"}
