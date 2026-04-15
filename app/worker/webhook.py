import asyncio
import logging
from decimal import Decimal
from uuid import UUID

import aiohttp

from app.config import get_settings
from app.core.exceptions import WebhookDeliveryError

logger = logging.getLogger(__name__)


async def send_webhook(
    webhook_url: str,
    payment_id: UUID,
    status: str,
    amount: Decimal,
    currency: str,
) -> None:
    """Send webhook notification with exponential backoff retry.

    Raises WebhookDeliveryError if all attempts are exhausted.
    """
    payload = {
        "payment_id": str(payment_id),
        "status": status,
        "amount": str(amount),
        "currency": currency,
    }

    for attempt in range(1, get_settings().WEBHOOK_MAX_RETRIES + 1):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    webhook_url,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as response:
                    if response.status < 500:
                        logger.info(
                            "Webhook delivered: payment_id=%s status=%s http=%s",
                            payment_id, status, response.status,
                        )
                        return
                    logger.warning(
                        "Webhook attempt %d/%d server error: payment_id=%s http=%s",
                        attempt, get_settings().WEBHOOK_MAX_RETRIES, payment_id, response.status,
                    )
        except Exception as exc:
            logger.warning(
                "Webhook attempt %d/%d exception: payment_id=%s error=%s",
                attempt, get_settings().WEBHOOK_MAX_RETRIES, payment_id, exc,
            )

        if attempt < get_settings().WEBHOOK_MAX_RETRIES:
            delay = get_settings().WEBHOOK_RETRY_BASE_DELAY * (2 ** (attempt - 1))
            await asyncio.sleep(delay)

    raise WebhookDeliveryError(payment_id, get_settings().WEBHOOK_MAX_RETRIES)
