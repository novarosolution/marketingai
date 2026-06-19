"""Tasks router tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID


@pytest.mark.asyncio
async def test_list_tasks(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.tasks.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get(f"/api/tasks?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_notifications_unread(client: AsyncClient, auth_override, mock_db):
    with patch.object(mock_db.notifications, "count_documents", new_callable=AsyncMock) as count:
        count.return_value = 3
        res = await client.get("/api/notifications/unread-count")
    assert res.status_code == 200
