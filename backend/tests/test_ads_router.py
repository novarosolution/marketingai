"""Ads management router tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID


@pytest.mark.asyncio
async def test_list_ad_campaigns(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.ads.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get(f"/api/ads/campaigns?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_sync_ads(client: AsyncClient, auth_override):
    with (
        patch(
            "app.routers.ads.sync_client_ads",
            new_callable=AsyncMock,
            return_value={"campaigns": 3, "adSets": 6},
        ),
        patch("app.routers.ads.log_audit", new_callable=AsyncMock),
    ):
        res = await client.post(f"/api/ads/sync?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200
    assert res.json()["campaigns"] == 3


@pytest.mark.asyncio
async def test_pause_requires_confirm(client: AsyncClient, auth_override, mock_db):
    from bson import ObjectId

    camp_id = ObjectId()
    with patch(
        "app.routers.ads.get_doc_or_404",
        new_callable=AsyncMock,
        return_value={
            "_id": camp_id,
            "clientId": TEST_CLIENT_ID,
            "externalId": "ext-1",
            "provider": "meta",
        },
    ):
        res = await client.post(
            f"/api/ads/campaigns/{camp_id}/pause",
            json={"confirm": False},
        )
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_pacing_alerts(client: AsyncClient, auth_override):
    with patch(
        "app.routers.ads.list_pacing_alerts",
        new_callable=AsyncMock,
        return_value=[{"entityType": "campaign", "severity": "warn"}],
    ):
        res = await client.get(f"/api/ads/pacing?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200
    assert len(res.json()) == 1
