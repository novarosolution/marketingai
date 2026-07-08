"""Assets and brand kits tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID

ASSET_ID = ObjectId()
SAMPLE_ASSET = {
    "_id": ASSET_ID,
    "clientId": TEST_CLIENT_ID,
    "type": "image",
    "url": "https://example.com/a.png",
    "name": "hero.png",
    "tags": ["social"],
    "folder": "campaigns",
    "mimeType": "image/png",
    "sizeBytes": 1000,
    "createdAt": datetime.now(UTC),
}


@pytest.mark.asyncio
async def test_list_assets(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.assets.assert_client_in_team", new_callable=AsyncMock), patch(
        "app.routers.assets.paginate", new_callable=AsyncMock
    ) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get(f"/api/assets?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_get_brand_kit(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.brand_kits.assert_client_in_team", new_callable=AsyncMock):
        mock_db.brand_kits.find_one = AsyncMock(return_value=None)
        mock_db.brand_kits.insert_one = AsyncMock(
            return_value=MagicMock(inserted_id=ObjectId())
        )
        res = await client.get(f"/api/brand-kits?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200
    assert "voice" in res.json()


@pytest.mark.asyncio
async def test_list_folders(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.assets.assert_client_in_team", new_callable=AsyncMock):
        mock_db.assets.aggregate = MagicMock(
            return_value=MagicMock(
                to_list=AsyncMock(return_value=[{"_id": "campaigns", "count": 3}])
            )
        )
        res = await client.get(f"/api/assets/folders?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200
    assert res.json()[0]["folder"] == "campaigns"
