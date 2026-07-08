"""Settings, billing, audit log, and integrations hub tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import TEST_TEAM_ID, TEST_USER


@pytest.mark.asyncio
async def test_integrations_hub(client: AsyncClient, auth_override, mock_db):
    mock_db.integrations.find_one = AsyncMock(return_value=None)
    mock_db.integrations.find = lambda q, p: _async_empty()
    mock_db.webhook_configs.count_documents = AsyncMock(return_value=0)
    mock_db.webhook_configs.find_one = AsyncMock(return_value=None)
    res = await client.get("/api/integrations/hub")
    assert res.status_code == 200
    data = res.json()
    assert len(data) >= 7
    kinds = {item["kind"] for item in data}
    assert "meta" in kinds
    assert "whatsapp" in kinds


async def _async_empty():
    if False:
        yield {}


@pytest.mark.asyncio
async def test_billing_subscription(client: AsyncClient, auth_override, mock_db):
    mock_db.billing_subscriptions.find_one = AsyncMock(return_value=None)
    mock_db.billing_subscriptions.insert_one = AsyncMock(
        return_value=type("R", (), {"inserted_id": TEST_TEAM_ID})()
    )
    mock_db.clients.distinct = AsyncMock(return_value=[])
    res = await client.get("/api/billing/subscription")
    assert res.status_code == 200
    assert "plan" in res.json()


@pytest.mark.asyncio
async def test_audit_logs_list(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.audit_logs.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get("/api/audit-logs")
    assert res.status_code == 200
    assert res.json()["items"] == []


@pytest.mark.asyncio
async def test_notification_prefs(client: AsyncClient, auth_override, mock_db):
    mock_db.users.update_one = AsyncMock()
    with patch("app.routers.settings.log_audit", new_callable=AsyncMock):
        res = await client.put(
            "/api/settings/notifications",
            json={
                "emailMentions": True,
                "emailTasks": False,
                "emailBriefing": True,
                "emailApprovals": True,
                "inAppAll": True,
                "digestDaily": False,
            },
        )
    assert res.status_code == 200
    assert res.json()["emailTasks"] is False
