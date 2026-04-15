import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.exceptions import OutboxPublishError
from app.models.outbox import OutboxEvent
from app.worker.outbox_publisher import publish_pending_events


def make_outbox_event(published: bool = False) -> OutboxEvent:
    event = OutboxEvent(
        id=uuid.uuid4(),
        event_type="payment.created",
        payload={"payment_id": str(uuid.uuid4()), "amount": "100.00"},
        published=published,
        attempts=0,
    )
    return event


class TestPublishPendingEvents:
    async def test_publishes_unpublished_events(self):
        event = make_outbox_event()
        mock_repo = MagicMock()
        mock_repo.get_unpublished = AsyncMock(return_value=[event])
        mock_repo.mark_published = AsyncMock()
        mock_repo.increment_attempts = AsyncMock()

        mock_session = MagicMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.commit = AsyncMock()

        mock_broker = AsyncMock()

        with patch("app.worker.outbox_publisher.async_session_factory", return_value=mock_session):
            with patch("app.worker.outbox_publisher.OutboxRepository", return_value=mock_repo):
                with patch("app.worker.outbox_publisher.broker", mock_broker):
                    await publish_pending_events()

        mock_broker.publish.assert_awaited_once()
        call_kwargs = mock_broker.publish.await_args
        assert call_kwargs.args[0] == event.payload
        mock_repo.mark_published.assert_awaited_once_with(event.id)

    async def test_skips_already_published_events(self):
        mock_repo = MagicMock()
        mock_repo.get_unpublished = AsyncMock(return_value=[])
        mock_repo.mark_published = AsyncMock()

        mock_session = MagicMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.commit = AsyncMock()

        mock_broker = AsyncMock()

        with patch("app.worker.outbox_publisher.async_session_factory", return_value=mock_session):
            with patch("app.worker.outbox_publisher.OutboxRepository", return_value=mock_repo):
                with patch("app.worker.outbox_publisher.broker", mock_broker):
                    await publish_pending_events()

        mock_broker.publish.assert_not_awaited()

    async def test_increments_attempts_on_broker_failure(self):
        event = make_outbox_event()
        mock_repo = MagicMock()
        mock_repo.get_unpublished = AsyncMock(return_value=[event])
        mock_repo.mark_published = AsyncMock()
        mock_repo.increment_attempts = AsyncMock()

        mock_session = MagicMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.commit = AsyncMock()

        mock_broker = AsyncMock()
        mock_broker.publish = AsyncMock(side_effect=Exception("RabbitMQ unavailable"))

        with patch("app.worker.outbox_publisher.async_session_factory", return_value=mock_session):
            with patch("app.worker.outbox_publisher.OutboxRepository", return_value=mock_repo):
                with patch("app.worker.outbox_publisher.broker", mock_broker):
                    with pytest.raises(OutboxPublishError):
                        await publish_pending_events()

        mock_repo.increment_attempts.assert_awaited_once_with(event.id)
        mock_repo.mark_published.assert_not_awaited()
