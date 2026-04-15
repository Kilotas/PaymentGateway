from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/payments_db"

    # RabbitMQ
    RABBITMQ_URL: str = "amqp://guest:guest@localhost:5672/"

    # API
    API_KEY: str = "secret-api-key"

    # Payment processing
    PAYMENT_PROCESSING_MIN_DELAY: float = 2.0
    PAYMENT_PROCESSING_MAX_DELAY: float = 5.0
    PAYMENT_SUCCESS_RATE: float = 0.9

    # Webhook
    WEBHOOK_MAX_RETRIES: int = 3
    WEBHOOK_RETRY_BASE_DELAY: float = 1.0

    # Outbox
    OUTBOX_POLL_INTERVAL: float = 5.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
