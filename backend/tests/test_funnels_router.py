"""Funnels router tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID

FUNNEL_ID = ObjectId()
SAMPLE_FUNNEL = {
    "_id": FUNNEL_ID,
    "clientId": TEST_CLIENT_ID,
    "name": "Lead Funnel",
    "steps": [
        {"id": "s1", "type": "page", "ref": "offer-page", "label": "Landing"},
        {"id": "s2", "type": "form", "ref": str(ObjectId()), "label": "Form"},
    ],
    "createdAt": datetime.now(UTC),
}


@pytest.mark.asyncio
async def test_list_funnels_empty(client: AsyncClient, auth_override):
    with patch("app.routers.funnels.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get("/api/funnels", params={"pageSize": 20})
    assert res.status_code == 200
    assert res.json()["items"] == []


@pytest.mark.asyncio
async def test_funnel_stats(client: AsyncClient, auth_override, mock_db):
    async def distinct_side_effect(*_args, **_kwargs):
        return [f"s{i}" for i in range(50)]

    mock_db.funnel_events.distinct = AsyncMock(side_effect=distinct_side_effect)

    with patch(
        "app.routers.funnels.get_doc_or_404",
        new_callable=AsyncMock,
        return_value=SAMPLE_FUNNEL,
    ):
        res = await client.get(f"/api/funnels/{FUNNEL_ID}/stats")

    assert res.status_code == 200
    body = res.json()
    assert body["name"] == "Lead Funnel"
    assert len(body["steps"]) == 2


@pytest.mark.asyncio
async def test_create_funnel(client: AsyncClient, auth_override, mock_db):
    mock_db.funnels.insert_one = AsyncMock(
        return_value=MagicMock(inserted_id=FUNNEL_ID)
    )
    mock_db.funnels.find_one = AsyncMock(return_value=SAMPLE_FUNNEL)

    with patch("app.routers.funnels.log_audit", new_callable=AsyncMock):
        with patch(
            "app.routers.funnels.get_doc_or_404",
            new_callable=AsyncMock,
            return_value=SAMPLE_FUNNEL,
        ):
            res = await client.post(
                "/api/funnels",
                json={
                    "clientId": str(TEST_CLIENT_ID),
                    "name": "Lead Funnel",
                    "steps": SAMPLE_FUNNEL["steps"],
                },
            )

    assert res.status_code == 201
    assert res.json()["name"] == "Lead Funnel"
