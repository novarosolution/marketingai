"""CRM deals router tests."""

from __future__ import annotations

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID, TEST_USER_ID

PIPELINE_ID = ObjectId()
SAMPLE_DEAL = {
    "_id": ObjectId(),
    "clientId": TEST_CLIENT_ID,
    "contactId": ObjectId(),
    "title": "Meta ads retainer",
    "value": 85000.0,
    "currency": "INR",
    "stage": "Proposal",
    "pipelineId": PIPELINE_ID,
    "probability": 40,
    "expectedClose": date(2026, 7, 1),
    "status": "open",
    "ownerId": TEST_USER_ID,
    "createdAt": datetime.now(UTC),
}


@pytest.mark.asyncio
async def test_list_deals_empty(client: AsyncClient, auth_override):
    with patch("app.routers.deals.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        with patch("app.routers.deals._enrich_deals", new_callable=AsyncMock) as enrich:
            enrich.return_value = []
            res = await client.get("/api/deals", params={"pageSize": 20})

    assert res.status_code == 200
    assert res.json()["items"] == []


@pytest.mark.asyncio
async def test_deal_stats(client: AsyncClient, auth_override, mock_db):
    mock_db.deals.find = MagicMock(
        return_value=MagicMock(
            to_list=AsyncMock(return_value=[{"value": 100000, "probability": 50}])
        )
    )
    mock_db.deals.count_documents = AsyncMock(side_effect=[2, 1])

    res = await client.get(
        "/api/deals/stats",
        params={"clientId": str(TEST_CLIENT_ID)},
    )

    assert res.status_code == 200
    body = res.json()
    assert body["pipelineValue"] == 100000
    assert body["forecast"] == 50000
    assert body["winRate"] == pytest.approx(66.7, abs=0.1)


@pytest.mark.asyncio
async def test_create_deal(client: AsyncClient, auth_override, mock_db):
    pipeline = {"_id": PIPELINE_ID, "stages": ["Qualified", "Proposal"]}
    mock_db.pipelines.find_one = AsyncMock(return_value=pipeline)
    mock_db.deals.insert_one = AsyncMock(
        return_value=MagicMock(inserted_id=SAMPLE_DEAL["_id"])
    )
    mock_db.deals.find_one = AsyncMock(return_value=SAMPLE_DEAL)
    mock_db.contacts.find_one = AsyncMock(return_value={"name": "Rajesh"})

    with (
        patch("app.routers.deals.get_doc_or_404", new_callable=AsyncMock) as get_doc,
        patch("app.routers.deals.log_audit", new_callable=AsyncMock),
        patch("app.routers.deals._enrich_deals", new_callable=AsyncMock) as enrich,
    ):
        get_doc.side_effect = [pipeline, SAMPLE_DEAL]
        enrich.return_value = [{**SAMPLE_DEAL, "contactName": "Rajesh"}]
        res = await client.post(
            "/api/deals",
            json={
                "clientId": str(TEST_CLIENT_ID),
                "title": "Meta ads retainer",
                "value": 85000,
                "stage": "Proposal",
                "pipelineId": str(PIPELINE_ID),
                "probability": 40,
            },
        )

    assert res.status_code == 201
    assert res.json()["title"] == "Meta ads retainer"


@pytest.mark.asyncio
async def test_update_deal_stage(client: AsyncClient, auth_override, mock_db):
    updated = {**SAMPLE_DEAL, "stage": "Negotiation", "probability": 60}
    mock_db.pipelines.find_one = AsyncMock(
        return_value={"stages": ["Qualified", "Proposal", "Negotiation"]}
    )
    mock_db.deals.update_one = AsyncMock()

    with (
        patch("app.routers.deals.get_doc_or_404", new_callable=AsyncMock) as get_doc,
        patch("app.routers.deals.log_audit", new_callable=AsyncMock),
        patch("app.routers.deals._enrich_deals", new_callable=AsyncMock) as enrich,
    ):
        get_doc.side_effect = [SAMPLE_DEAL, updated]
        enrich.return_value = [updated]
        res = await client.patch(
            f"/api/deals/{SAMPLE_DEAL['_id']}",
            json={"stage": "Negotiation"},
        )

    assert res.status_code == 200
    assert res.json()["stage"] == "Negotiation"
