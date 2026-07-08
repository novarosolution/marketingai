"""Analytics router tests with mocked service layer."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_analytics_overview_requires_auth(mock_db):
    from httpx import ASGITransport, AsyncClient

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res = await ac.get(
            "/api/analytics/overview",
            params={"clientId": "507f1f77bcf86cd799439011"},
        )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_analytics_overview(
    client: AsyncClient, mock_analytics, auth_override
):
    client_id = "507f1f77bcf86cd799439011"
    res = await client.get(
        "/api/analytics/overview",
        params={"clientId": client_id, "range": "30d"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["kpis"]["roas"] == 3.2
    assert body["kpis"]["leads"] == 120
    mock_analytics.get_overview.assert_awaited_once()


@pytest.mark.asyncio
async def test_analytics_channels(
    client: AsyncClient, mock_analytics, auth_override
):
    res = await client.get(
        "/api/analytics/channels",
        params={"clientId": "507f1f77bcf86cd799439011", "range": "30d"},
    )
    assert res.status_code == 200
    assert len(res.json()["channels"]) == 1


@pytest.mark.asyncio
async def test_analytics_funnel(
    client: AsyncClient, mock_analytics, auth_override
):
    res = await client.get(
        "/api/analytics/funnel",
        params={"clientId": "507f1f77bcf86cd799439011"},
    )
    assert res.status_code == 200
    assert res.json()["funnel"][0]["stage"] == "reach"
