"""Phase 7 — founder dashboard, client DPDP, limits."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import TEST_TEAM_ID


@pytest.mark.asyncio
async def test_founder_dashboard(client: AsyncClient, auth_override, mock_db):
    with patch(
        "app.routers.clients.get_founder_dashboard",
        new_callable=AsyncMock,
        return_value={
            "clientCount": 2,
            "totalActiveDeals": 3,
            "totalPipelineValue": 250000.0,
            "totalOverdueInvoices": 1,
            "totalPendingApprovals": 2,
            "avgHealthScore": 72,
            "recentActivity": [],
            "clients": [
                {
                    "clientId": "abc",
                    "name": "Test Client",
                    "status": "active",
                    "subAccountId": "sub1",
                    "subAccountName": "Main",
                    "spend": 1000,
                    "leads": 10,
                    "mrr": 500,
                    "healthScore": 72,
                    "roas": 2.5,
                    "activeDeals": 2,
                    "pipelineValue": 100000,
                    "overdueInvoices": 1,
                    "pendingApprovals": 1,
                    "lastActivityAt": "2026-06-01T00:00:00",
                }
            ],
        },
    ):
        res = await client.get("/api/clients/founder-dashboard")
    assert res.status_code == 200
    body = res.json()
    assert body["clientCount"] == 2
    assert body["totalActiveDeals"] == 3


@pytest.mark.asyncio
async def test_founder_dashboard_requires_founder(client: AsyncClient, mock_db):
    from app.dependencies.auth import get_current_user
    from app.main import app

    async def member_user():
        return {
            "_id": "user1",
            "teamId": TEST_TEAM_ID,
            "role": "member",
            "email": "member@test.in",
        }

    app.dependency_overrides[get_current_user] = member_user
    try:
        res = await client.get("/api/clients/founder-dashboard")
        assert res.status_code == 403
    finally:
        app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_client_export(client: AsyncClient, auth_override, mock_db):
    with patch(
        "app.routers.clients.assert_client_in_team",
        new_callable=AsyncMock,
        return_value={"_id": "abc", "name": "Test"},
    ), patch(
        "app.routers.clients.export_client_data",
        new_callable=AsyncMock,
        return_value={"exportedAt": "2026-06-01", "client": {}, "collections": {}},
    ), patch("app.routers.clients.log_audit", new_callable=AsyncMock):
        res = await client.get("/api/clients/abc/export")
    assert res.status_code == 200
    assert "application/json" in res.headers.get("content-type", "")


@pytest.mark.asyncio
async def test_client_erase_founder_only(client: AsyncClient, auth_override, mock_db):
    with patch(
        "app.routers.clients.assert_client_in_team",
        new_callable=AsyncMock,
        return_value={"_id": "abc"},
    ), patch(
        "app.routers.clients.erase_client_data",
        new_callable=AsyncMock,
        return_value={"status": "erased", "clientId": "abc", "deleted": {"contacts": 1}},
    ):
        res = await client.post("/api/clients/abc/erase")
    assert res.status_code == 200
    assert res.json()["status"] == "erased"


@pytest.mark.asyncio
async def test_health_integrations(client: AsyncClient):
    res = await client.get("/health/integrations")
    assert res.status_code == 200
    body = res.json()
    assert "mongodb" in body
    assert body["mongodb"] in ("LIVE", "MOCK")
