"""Messages router tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID

CONTACT_ID = ObjectId()
MESSAGE_ID = ObjectId()
SAMPLE_MESSAGE = {
    "_id": MESSAGE_ID,
    "clientId": TEST_CLIENT_ID,
    "contactId": CONTACT_ID,
    "channel": "whatsapp",
    "direction": "outbound",
    "body": "Hello",
    "status": "sent",
    "createdAt": datetime.now(UTC),
}


@pytest.mark.asyncio
async def test_list_threads(client: AsyncClient, auth_override, mock_db):
    mock_db.messages.aggregate = MagicMock(
        return_value=MagicMock(
            to_list=AsyncMock(return_value=[]),
        )
    )
    res = await client.get(
        f"/api/messages/threads?clientId={TEST_CLIENT_ID}"
    )
    assert res.status_code == 200
    assert res.json() == []


@pytest.mark.asyncio
async def test_send_message(client: AsyncClient, auth_override, mock_db):
    mock_db.contacts.find_one = AsyncMock(return_value={"name": "Rajesh"})
    with (
        patch(
            "app.routers.messages.send_outbound",
            new_callable=AsyncMock,
            return_value=SAMPLE_MESSAGE,
        ),
        patch("app.routers.messages.log_audit", new_callable=AsyncMock),
    ):
        res = await client.post(
            f"/api/messages/send?clientId={TEST_CLIENT_ID}",
            json={
                "contactId": str(CONTACT_ID),
                "channel": "whatsapp",
                "body": "Hello there",
            },
        )
    assert res.status_code == 201
    assert res.json()["body"] == "Hello"


@pytest.mark.asyncio
async def test_broadcast(client: AsyncClient, auth_override):
    with (
        patch(
            "app.routers.messages.broadcast_to_segment",
            new_callable=AsyncMock,
            return_value=(5, 1, []),
        ),
        patch("app.routers.messages.log_audit", new_callable=AsyncMock),
    ):
        res = await client.post(
            "/api/messages/broadcast",
            json={
                "clientId": str(TEST_CLIENT_ID),
                "segmentId": str(ObjectId()),
                "channel": "whatsapp",
                "body": "Hi {{name}}, special offer!",
            },
        )
    assert res.status_code == 200
    assert res.json()["sent"] == 5
