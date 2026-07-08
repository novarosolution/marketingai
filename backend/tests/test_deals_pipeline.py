"""Pipeline / deals feature tests."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from app.services.deal_pipeline import (
    find_rotting_deals,
    rotting_reason,
    validate_lost_reason,
    weighted_forecast,
)
from tests.conftest import TEST_CLIENT_ID, TEST_USER_ID
from tests.fake_mongo import FakeCollection, FakeDB

PIPELINE_ID = ObjectId()
CONTACT_ID = ObjectId()
DEAL_ID = ObjectId()
SUB_ID = ObjectId()

# Fixed clock so rotting tests do not drift as the calendar advances.
FIXED_NOW = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)

SAMPLE_DEAL = {
    "_id": DEAL_ID,
    "clientId": TEST_CLIENT_ID,
    "contactId": CONTACT_ID,
    "title": "Meta ads retainer",
    "value": 85000.0,
    "currency": "INR",
    "stage": "Proposal",
    "pipelineId": PIPELINE_ID,
    "probability": 40,
    "expectedClose": date(2026, 7, 1),
    "status": "open",
    "ownerId": TEST_USER_ID,
    "createdAt": FIXED_NOW - timedelta(days=20),
    "stageChangedAt": FIXED_NOW - timedelta(days=20),
}


@pytest.mark.asyncio
async def test_weighted_forecast():
    deals = [{"value": 100000, "probability": 50}, {"value": 50000, "probability": 80}]
    assert weighted_forecast(deals) == 90000.0


def test_rotting_reason_stage_stale():
    deal = {**SAMPLE_DEAL, "status": "open"}
    assert rotting_reason(deal, rotting_days=14, now=FIXED_NOW) == "stage_stale"


def test_rotting_reason_overdue_close():
    deal = {
        **SAMPLE_DEAL,
        "status": "open",
        "expectedClose": date(2026, 6, 1),
        "stageChangedAt": FIXED_NOW - timedelta(days=5),
    }
    assert rotting_reason(deal, rotting_days=14, now=FIXED_NOW) == "overdue_close"


def test_validate_lost_reason_required():
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        validate_lost_reason({"status": "lost"}, {})
    assert "lostReason" in exc.value.detail


@pytest.mark.asyncio
async def test_find_rotting_deals_fake_db():
    db = FakeDB()
    await db.deals.insert_one(SAMPLE_DEAL)
    await db.pipelines.insert_one(
        {
            "_id": PIPELINE_ID,
            "clientId": TEST_CLIENT_ID,
            "name": "Sales",
            "stages": ["Proposal"],
            "rottingDays": 14,
        }
    )
    with patch("app.services.deal_pipeline.utc_now", return_value=FIXED_NOW):
        rows = await find_rotting_deals(
            db, client_id=str(TEST_CLIENT_ID), pipeline_id=str(PIPELINE_ID)
        )
    assert len(rows) == 1
    assert rows[0]["reason"] == "stage_stale"


@pytest.mark.asyncio
async def test_list_rotting_endpoint(client: AsyncClient, auth_override, mock_db):
    with (
        patch(
            "app.routers.deals.assert_client_in_team",
            new_callable=AsyncMock,
            return_value={"_id": TEST_CLIENT_ID},
        ),
        patch(
            "app.routers.deals.find_rotting_deals",
            new_callable=AsyncMock,
            return_value=[
                {
                    "dealId": str(DEAL_ID),
                    "title": "Stale deal",
                    "stage": "Proposal",
                    "value": 50000,
                    "daysStale": 21,
                    "reason": "stage_stale",
                }
            ],
        ),
    ):
        res = await client.get(
            "/api/deals/rotting",
            params={"clientId": str(TEST_CLIENT_ID)},
        )
    assert res.status_code == 200
    assert res.json()[0]["daysStale"] == 21


@pytest.mark.asyncio
async def test_mark_lost_requires_reason(client: AsyncClient, auth_override, mock_db):
    mock_db.deals.update_one = AsyncMock()
    with (
        patch("app.routers.deals.get_doc_or_404", new_callable=AsyncMock) as get_doc,
        patch(
            "app.routers.deals.assert_client_in_team",
            new_callable=AsyncMock,
            return_value=SAMPLE_DEAL,
        ),
    ):
        get_doc.return_value = SAMPLE_DEAL
        res = await client.patch(
            f"/api/deals/{DEAL_ID}",
            json={"status": "lost"},
        )
    assert res.status_code == 400
    assert "lostReason" in res.json()["detail"]


@pytest.mark.asyncio
async def test_create_invoice_from_won_deal(client: AsyncClient, auth_override, mock_db):
    won_deal = {**SAMPLE_DEAL, "status": "won"}
    invoice_doc = {
        "_id": ObjectId(),
        "invoiceNumber": "INV-0001",
        "amount": 85000,
    }
    with (
        patch("app.routers.deals.get_doc_or_404", new_callable=AsyncMock) as get_doc,
        patch(
            "app.routers.deals.assert_client_in_team",
            new_callable=AsyncMock,
            return_value=won_deal,
        ),
        patch(
            "app.routers.deals.create_invoice_from_won_deal",
            new_callable=AsyncMock,
            return_value=invoice_doc,
        ),
        patch("app.routers.deals.log_audit", new_callable=AsyncMock),
    ):
        get_doc.return_value = won_deal
        res = await client.post(f"/api/deals/{DEAL_ID}/create-invoice")
    assert res.status_code == 200
    assert res.json()["invoiceNumber"] == "INV-0001"


@pytest.mark.asyncio
async def test_list_deals_requires_client_id(client: AsyncClient, auth_override):
    res = await client.get("/api/deals")
    assert res.status_code == 400
