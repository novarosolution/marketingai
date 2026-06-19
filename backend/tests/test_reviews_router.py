"""Reviews router tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID


@pytest.mark.asyncio
async def test_list_reviews(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.reviews.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get(f"/api/reviews?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_review_stats(client: AsyncClient, auth_override):
    with patch(
        "app.routers.reviews.get_review_stats",
        new_callable=AsyncMock,
        return_value={
            "clientId": str(TEST_CLIENT_ID),
            "avgRating": 4.5,
            "total": 10,
            "unreplied": 2,
            "bySource": {"google": 6, "fb": 4},
            "trend": [{"date": "2026-01-01", "avgRating": 4.5, "count": 2}],
        },
    ):
        res = await client.get(f"/api/reviews/stats?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200
    assert res.json()["avgRating"] == 4.5


@pytest.mark.asyncio
async def test_sync_reviews(client: AsyncClient, auth_override):
    with (
        patch(
            "app.routers.reviews.sync_client_reviews",
            new_callable=AsyncMock,
            return_value={"google": 3, "fb": 2, "total": 5},
        ),
        patch("app.routers.reviews.log_audit", new_callable=AsyncMock),
    ):
        res = await client.post(f"/api/reviews/sync?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200
