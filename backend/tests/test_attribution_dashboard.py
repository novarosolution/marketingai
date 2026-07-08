"""Attribution and dashboard tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID


@pytest.mark.asyncio
async def test_attribution(client: AsyncClient, auth_override):
    with patch(
        "app.routers.analytics.compute_attribution",
        new_callable=AsyncMock,
        return_value={
            "clientId": str(TEST_CLIENT_ID),
            "model": "linear",
            "range": "30d",
            "credits": [{"channel": "meta", "source": "ads", "credit": 1.0, "conversions": 1, "revenue": 1000}],
            "totalConversions": 1,
            "totalRevenue": 1000,
        },
    ):
        res = await client.get(
            f"/api/analytics/attribution?clientId={TEST_CLIENT_ID}&model=linear"
        )
    assert res.status_code == 200
    assert res.json()["model"] == "linear"


@pytest.mark.asyncio
async def test_list_dashboards(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.dashboards.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get(f"/api/dashboards?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200
