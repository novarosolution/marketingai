"""Public form submit tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID

FORM_ID = ObjectId()
SAMPLE_FORM = {
    "_id": FORM_ID,
    "clientId": TEST_CLIENT_ID,
    "name": "Test Form",
    "fields": [
        {"id": "1", "type": "text", "label": "Name", "name": "name", "required": True},
        {"id": "2", "type": "email", "label": "Email", "name": "email", "required": True},
    ],
    "settings": {
        "submitMessage": "Thanks!",
        "dpdpConsentRequired": True,
        "honeypotField": "_hp",
        "tags": ["form-lead"],
        "automationRules": [],
    },
}


@pytest.mark.asyncio
async def test_public_form_submit(client: AsyncClient, mock_db):
    mock_db.forms.find_one = AsyncMock(return_value=SAMPLE_FORM)

    with patch(
        "app.routers.public.process_form_submit",
        new_callable=AsyncMock,
        return_value=(str(ObjectId()), "Thanks!"),
    ) as submit:
        res = await client.post(
            f"/api/public/forms/{FORM_ID}/submit",
            json={
                "data": {"name": "Raj", "email": "raj@test.com", "_hp": ""},
                "consentGiven": True,
            },
        )

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["message"] == "Thanks!"
    submit.assert_awaited_once()


@pytest.mark.asyncio
async def test_public_landing_page_not_found(client: AsyncClient, mock_db):
    mock_db.landing_pages.find_one = AsyncMock(return_value=None)
    res = await client.get("/api/public/landing-pages/missing-slug")
    assert res.status_code == 404
