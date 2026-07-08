"""Email campaigns router tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID

SEGMENT_ID = ObjectId()
CAMPAIGN_ID = ObjectId()
SAMPLE_CAMPAIGN = {
    "_id": CAMPAIGN_ID,
    "clientId": TEST_CLIENT_ID,
    "name": "Nurture #1",
    "subject": "Hello",
    "html": "<p>Hi</p>",
    "blocks": [],
    "segmentId": SEGMENT_ID,
    "status": "draft",
    "stats": {"sent": 0, "opens": 0, "clicks": 0, "unsub": 0},
    "createdAt": datetime.now(UTC),
}


@pytest.mark.asyncio
async def test_list_email_campaigns_empty(client: AsyncClient, auth_override):
    with patch("app.routers.email_campaigns.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get("/api/email-campaigns")
    assert res.status_code == 200
    assert res.json()["items"] == []


@pytest.mark.asyncio
async def test_create_segment(client: AsyncClient, auth_override, mock_db):
    mock_db.segments.insert_one = AsyncMock(
        return_value=MagicMock(inserted_id=SEGMENT_ID)
    )
    sample = {
        "_id": SEGMENT_ID,
        "clientId": TEST_CLIENT_ID,
        "name": "Leads",
        "rules": [],
        "createdAt": datetime.now(UTC),
    }
    with patch("app.routers.segments.log_audit", new_callable=AsyncMock):
        with patch(
            "app.routers.segments.get_doc_or_404",
            new_callable=AsyncMock,
            return_value=sample,
        ):
            res = await client.post(
                "/api/segments",
                json={"clientId": str(TEST_CLIENT_ID), "name": "Leads", "rules": []},
            )
    assert res.status_code == 201


@pytest.mark.asyncio
async def test_send_campaign(client: AsyncClient, auth_override, mock_db):
    with (
        patch(
            "app.routers.email_campaigns.get_doc_or_404",
            new_callable=AsyncMock,
            return_value=SAMPLE_CAMPAIGN,
        ),
        patch(
            "app.routers.email_campaigns.send_campaign",
            new_callable=AsyncMock,
            return_value=(10, 0, []),
        ),
        patch("app.routers.email_campaigns.log_audit", new_callable=AsyncMock),
    ):
        res = await client.post(f"/api/email-campaigns/{CAMPAIGN_ID}/send")
    assert res.status_code == 200
    assert res.json()["sent"] == 10
