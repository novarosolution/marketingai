"""Form stats endpoint tests."""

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
    "name": "Contact Form",
    "fields": [],
    "settings": {"tags": ["form-lead"]},
    "createdAt": datetime.now(UTC),
}


@pytest.mark.asyncio
async def test_form_stats_counts(client: AsyncClient, auth_override, mock_db):
    mock_db.contacts.count_documents = AsyncMock(side_effect=[42, 7])

    with patch(
        "app.routers.forms.get_doc_or_404",
        new_callable=AsyncMock,
        return_value=SAMPLE_FORM,
    ):
        res = await client.get(f"/api/forms/{FORM_ID}/stats")

    assert res.status_code == 200
    body = res.json()
    assert body["formId"] == str(FORM_ID)
    assert body["submissionCount"] == 42
    assert body["leadsThisMonth"] == 7
    assert mock_db.contacts.count_documents.await_count == 2


@pytest.mark.asyncio
async def test_form_stats_not_found(client: AsyncClient, auth_override):
    with patch(
        "app.routers.forms.get_doc_or_404",
        new_callable=AsyncMock,
        side_effect=__import__("fastapi").HTTPException(status_code=404, detail="Not found"),
    ):
        res = await client.get(f"/api/forms/{ObjectId()}/stats")

    assert res.status_code == 404
