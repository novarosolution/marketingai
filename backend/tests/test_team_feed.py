"""Team feed endpoint tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_team_feed_requires_auth(mock_db):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res = await ac.get(
            "/api/team-feed",
            params={"clientId": "507f1f77bcf86cd799439011"},
        )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_team_feed_returns_items(client: AsyncClient, auth_override):
    sample = [
        {
            "kind": "task",
            "at": "2026-06-15T10:00:00Z",
            "title": "Updated landing page copy",
            "meta": {"status": "in_progress", "taskId": "abc123"},
        }
    ]
    with patch(
        "app.routers.team_feed.get_team_feed",
        new_callable=AsyncMock,
        return_value=sample,
    ):
        res = await client.get(
            "/api/team-feed",
            params={"clientId": "507f1f77bcf86cd799439011", "limit": 8},
        )

    assert res.status_code == 200
    body = res.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["kind"] == "task"
