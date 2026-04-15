import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.exceptions import WebhookDeliveryError
from app.worker.webhook import send_webhook

PAYMENT_ID = uuid.uuid4()
WEBHOOK_URL = "http://example.com/webhook"


def make_mock_response(status: int) -> MagicMock:
    response = MagicMock()
    response.status = status
    response.__aenter__ = AsyncMock(return_value=response)
    response.__aexit__ = AsyncMock(return_value=False)
    return response


def make_mock_session(response: MagicMock) -> MagicMock:
    session = MagicMock()
    session.post = MagicMock(return_value=response)
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session


class TestSendWebhook:
    async def test_succeeds_on_first_attempt(self):
        response = make_mock_response(200)
        session = make_mock_session(response)

        with patch("aiohttp.ClientSession", return_value=session):
            await send_webhook(WEBHOOK_URL, PAYMENT_ID, "succeeded", "100.00", "RUB")

    async def test_succeeds_on_second_attempt_after_server_error(self):
        ok_response = make_mock_response(200)
        error_response = make_mock_response(500)

        session = MagicMock()
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)
        session.post = MagicMock(side_effect=[error_response, ok_response])

        with patch("aiohttp.ClientSession", return_value=session):
            with patch("asyncio.sleep", new_callable=AsyncMock):
                await send_webhook(WEBHOOK_URL, PAYMENT_ID, "succeeded", "100.00", "RUB")

    async def test_raises_after_all_attempts_exhausted(self):
        error_response = make_mock_response(500)
        session = make_mock_session(error_response)
        # Return error_response on every call
        session.post = MagicMock(return_value=error_response)

        with patch("aiohttp.ClientSession", return_value=session):
            with patch("asyncio.sleep", new_callable=AsyncMock):
                with pytest.raises(WebhookDeliveryError) as exc_info:
                    await send_webhook(WEBHOOK_URL, PAYMENT_ID, "succeeded", "100.00", "RUB")

        assert exc_info.value.payment_id == PAYMENT_ID

    async def test_treats_4xx_as_delivered(self):
        """Client-side errors (4xx) mean the URL is reachable — consider delivered."""
        response = make_mock_response(404)
        session = make_mock_session(response)

        with patch("aiohttp.ClientSession", return_value=session):
            await send_webhook(WEBHOOK_URL, PAYMENT_ID, "succeeded", "100.00", "RUB")

    async def test_retries_on_network_exception(self):
        ok_response = make_mock_response(200)

        session = MagicMock()
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)
        # First call raises, second succeeds
        session.post = MagicMock(side_effect=[Exception("connection refused"), ok_response])

        with patch("aiohttp.ClientSession", return_value=session):
            with patch("asyncio.sleep", new_callable=AsyncMock):
                await send_webhook(WEBHOOK_URL, PAYMENT_ID, "succeeded", "100.00", "RUB")
