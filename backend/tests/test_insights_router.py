"""Insights router tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_insights_empty(client: AsyncClient, auth_override):
    with patch("app.routers.insights.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get("/api/insights", params={"pageSize": 6})

    assert res.status_code == 200
    body = res.json()
    assert body["items"] == []
    assert body["total"] == 0
