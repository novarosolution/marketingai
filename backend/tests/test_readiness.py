"""Setup & readiness checklist — founder RBAC and live state."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from bson import ObjectId
from httpx import AsyncClient

from app.config import Settings
from app.services.readiness import (
    _evaluate_core_config,
    build_readiness_checklist,
)
from tests.conftest import TEST_TEAM_ID, TEST_USER


@pytest.fixture
def webhook_receipts_mock(mock_db):
    receipts_coll = MagicMock()
    receipts_coll.find.return_value.to_list = AsyncMock(return_value=[])
    mock_db.webhook_receipts = receipts_coll
    return mock_db


def test_core_config_flags_dev_jwt_partial():
    cfg = Settings(
        env="dev",
        jwt_secret="change-me",
        jwt_refresh_secret="change-me-refresh",
        encryption_key="",
        mongodb_uri="mongodb://localhost:27017/novaro",
    )
    items = {i.id: i for i in _evaluate_core_config(cfg)}
    assert items["jwt_secrets"].status == "partial"
    assert items["jwt_secrets"].live_mock == "MOCK"
    assert items["mongodb_uri"].status in ("partial", "done")


@pytest.mark.asyncio
async def test_readiness_checklist_founder_only(client: AsyncClient, mock_db):
    from app.dependencies.auth import get_current_user

    from app.main import app

    app.dependency_overrides[get_current_user] = lambda: {**TEST_USER, "role": "member"}
    res = await client.get("/api/readiness/checklist")
    assert res.status_code == 403
    app.dependency_overrides[get_current_user] = lambda: TEST_USER


@pytest.mark.asyncio
async def test_readiness_checklist_returns_sections(
    client: AsyncClient, auth_override, webhook_receipts_mock
):
    webhook_receipts_mock.clients.find.return_value.sort.return_value.to_list = AsyncMock(
        return_value=[]
    )
    webhook_receipts_mock.clients.count_documents = AsyncMock(return_value=0)

    res = await client.get("/api/readiness/checklist")
    assert res.status_code == 200
    body = res.json()
    assert "readyPct" in body
    assert body["coreConfig"]["title"] == "Core config"
    assert any(p["id"] == "ai_pollinations" for p in body["aiProviders"]["items"])
    assert len(body["webhooks"]) >= 6
    assert body["env"] in ("dev", "staging", "prod")


@pytest.mark.asyncio
async def test_readiness_includes_demo_clients_missing(auth_override, webhook_receipts_mock):
    webhook_receipts_mock.clients.find.return_value.sort.return_value.to_list = AsyncMock(
        return_value=[]
    )
    webhook_receipts_mock.clients.count_documents = AsyncMock(return_value=2)

    checklist = await build_readiness_checklist(webhook_receipts_mock, team_id=TEST_TEAM_ID)
    demo_item = next(i for i in checklist.production.items if i.id == "demo_data_removed")
    assert demo_item.status == "missing"
    assert "demo client" in demo_item.detail.lower()


@pytest.mark.asyncio
async def test_readiness_client_completeness(auth_override, webhook_receipts_mock):
    client_doc = {
        "_id": ObjectId(),
        "name": "Acme Co",
        "industry": "Retail",
        "contact": {"email": "a@acme.in", "phone": "+911234567890"},
        "brandProfile": {
            "about": "We sell things",
            "offerings": [{"name": "Product"}],
            "personas": [{"name": "Buyer"}],
            "voice": {"tone": "friendly"},
            "goals": {"goals": ["leads"]},
            "primaryLogoAssetId": "logo1",
        },
        "setupWizard": {
            "completedSteps": ["portal", "connect"],
        },
    }
    webhook_receipts_mock.clients.find.return_value.sort.return_value.to_list = AsyncMock(
        return_value=[client_doc]
    )
    webhook_receipts_mock.clients.count_documents = AsyncMock(return_value=0)

    checklist = await build_readiness_checklist(webhook_receipts_mock, team_id=TEST_TEAM_ID)
    assert len(checklist.clients) == 1
    assert checklist.clients[0].completeness_pct == 100.0
    assert checklist.clients[0].status == "done"


@pytest.mark.asyncio
async def test_webhook_last_received_from_db(auth_override, webhook_receipts_mock):
    webhook_receipts_mock.clients.find.return_value.sort.return_value.to_list = AsyncMock(
        return_value=[]
    )
    webhook_receipts_mock.clients.count_documents = AsyncMock(return_value=0)
    ts = datetime(2025, 6, 1, 12, 0, tzinfo=UTC)
    webhook_receipts_mock.webhook_receipts.find.return_value.to_list = AsyncMock(
        return_value=[{"webhookId": "meta", "lastReceivedAt": ts}]
    )

    checklist = await build_readiness_checklist(webhook_receipts_mock, team_id=TEST_TEAM_ID)
    meta = next(w for w in checklist.webhooks if w.id == "meta")
    assert meta.last_received_at == ts
    assert meta.status == "done"
