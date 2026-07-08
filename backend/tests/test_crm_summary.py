"""CRM summary analytics endpoint tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID


@pytest.mark.asyncio
async def test_crm_summary_requires_auth(mock_db):
    from app.main import app
    from httpx import ASGITransport

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get(
            "/api/analytics/crm-summary",
            params={"clientId": TEST_CLIENT_ID},
        )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_crm_summary_returns_counts(client: AsyncClient, auth_override, mock_db):
    with patch(
        "app.routers.analytics.assert_client_in_team",
        new_callable=AsyncMock,
    ), patch(
        "app.routers.analytics.analytics_service.get_crm_summary",
        new_callable=AsyncMock,
        return_value={
            "clientId": str(TEST_CLIENT_ID),
            "mqlCount": 5,
            "sqlCount": 2,
            "openDeals": 3,
            "pipelineValue": 120000.0,
            "pendingApprovals": 1,
        },
    ):
        res = await client.get(
            "/api/analytics/crm-summary",
            params={"clientId": TEST_CLIENT_ID},
        )
    assert res.status_code == 200
    body = res.json()
    assert body["mqlCount"] == 5
    assert body["openDeals"] == 3
    assert body["pipelineValue"] == 120000.0
