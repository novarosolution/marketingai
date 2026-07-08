"""CRM deals router tests."""

from __future__ import annotations

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID, TEST_USER_ID

from app.models.deal import DealRead


def test_deal_read_coerces_datetime_expected_close():
    deal = DealRead.model_validate(
        {
            "_id": str(ObjectId()),
            "clientId": str(TEST_CLIENT_ID),
            "title": "Demo",
            "value": 1,
            "stage": "Proposal",
            "pipelineId": str(ObjectId()),
            "expectedClose": datetime(2026, 6, 26, 11, 7, 10),
            "createdAt": datetime.now(UTC),
        }
    )
    assert deal.expected_close == date(2026, 6, 26)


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
    with (
        patch(
            "app.routers.deals.assert_client_in_team",
            new_callable=AsyncMock,
            return_value={"_id": TEST_CLIENT_ID},
        ),
        patch("app.routers.deals.paginate", new_callable=AsyncMock) as paginate,
        patch("app.routers.deals._enrich_deals", new_callable=AsyncMock) as enrich,
        patch(
            "app.routers.deals._pipeline_rotting_days",
            new_callable=AsyncMock,
            return_value=14,
        ),
    ):
        paginate.return_value = ([], 0)
        enrich.return_value = []
        res = await client.get(
            "/api/deals",
            params={"clientId": str(TEST_CLIENT_ID), "pageSize": 20},
        )

    assert res.status_code == 200
    assert res.json()["items"] == []


@pytest.mark.asyncio
async def test_deal_stats(client: AsyncClient, auth_override, mock_db):
    with patch(
        "app.routers.deals.assert_client_in_team",
        new_callable=AsyncMock,
        return_value={"_id": TEST_CLIENT_ID},
    ), patch(
        "app.routers.deals.find_rotting_deals",
        new_callable=AsyncMock,
        return_value=[],
    ):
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
    assert body["weightedForecast"] == 50000
    assert body["winRate"] == pytest.approx(66.7, abs=0.1)


@pytest.mark.asyncio
async def test_create_deal(client: AsyncClient, auth_override, mock_db):
    pipeline = {
        "_id": PIPELINE_ID,
        "clientId": TEST_CLIENT_ID,
        "stages": ["Qualified", "Proposal"],
        "rottingDays": 14,
    }
    mock_db.pipelines.find_one = AsyncMock(return_value=pipeline)
    mock_db.deals.insert_one = AsyncMock(
        return_value=MagicMock(inserted_id=SAMPLE_DEAL["_id"])
    )
    mock_db.deals.find_one = AsyncMock(return_value=SAMPLE_DEAL)

    with (
        patch("app.routers.deals.get_doc_or_404", new_callable=AsyncMock) as get_doc,
        patch(
            "app.routers.deals.assert_client_in_team",
            new_callable=AsyncMock,
            return_value={"_id": TEST_CLIENT_ID},
        ),
        patch("app.routers.deals.log_audit", new_callable=AsyncMock),
        patch("app.routers.deals._enrich_deals", new_callable=AsyncMock) as enrich,
    ):
        get_doc.side_effect = [pipeline, SAMPLE_DEAL]
        enrich.return_value = [{**SAMPLE_DEAL, "contactName": ""}]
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
    pipeline = {
        "_id": PIPELINE_ID,
        "stages": ["Qualified", "Proposal", "Negotiation"],
        "rottingDays": 14,
    }
    mock_db.pipelines.find_one = AsyncMock(return_value=pipeline)
    mock_db.deals.update_one = AsyncMock()

    with (
        patch("app.routers.deals.get_doc_or_404", new_callable=AsyncMock) as get_doc,
        patch(
            "app.routers.deals.assert_client_in_team",
            new_callable=AsyncMock,
            return_value=SAMPLE_DEAL,
        ),
        patch("app.routers.deals.log_audit", new_callable=AsyncMock),
        patch("app.routers.deals._enrich_deals", new_callable=AsyncMock) as enrich,
        patch(
            "app.routers.deals.run_stage_automations",
            new_callable=AsyncMock,
            return_value=[],
        ),
        patch(
            "app.routers.deals._pipeline_rotting_days",
            new_callable=AsyncMock,
            return_value=14,
        ),
    ):
        get_doc.side_effect = [SAMPLE_DEAL, updated]
        enrich.return_value = [updated]
        res = await client.patch(
            f"/api/deals/{SAMPLE_DEAL['_id']}",
            json={"stage": "Negotiation"},
        )

    assert res.status_code == 200
    assert res.json()["stage"] == "Negotiation"
