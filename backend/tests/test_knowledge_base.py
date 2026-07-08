"""Client knowledge base — brand profile and get_client_context."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from app.models.brand_profile import BrandProfile, Offering
from app.services.brand_profile_merge import merge_brand_profile
from app.services.context import format_brand_profile, get_client_context
from tests.conftest import TEST_CLIENT_ID, TEST_TEAM_ID


def test_offering_price_validation():
    with pytest.raises(ValueError):
        Offering(name="Test", priceMin=500, priceMax=100)


def test_merge_brand_profile_voice():
    merged = merge_brand_profile(
        {"voice": {"tone": "friendly", "doSay": ["hello"]}},
        {"voice": {"dontSay": ["cheap"]}},
    )
    assert merged["voice"]["tone"] == "friendly"
    assert merged["voice"]["doSay"] == ["hello"]
    assert merged["voice"]["dontSay"] == ["cheap"]


def test_format_brand_profile_includes_offerings():
    text = format_brand_profile(
        {
            "brandName": "Sahaj",
            "oneLiner": "Wellness in Pune",
            "offerings": [{"name": "Detox", "priceMin": 1000, "priceMax": 2000}],
            "voice": {"tone": "warm"},
        },
        {"name": "Sahaj Clinic", "industry": "Healthcare", "type": "service"},
    )
    assert "Detox" in text
    assert "Wellness in Pune" in text
    assert "warm" in text


@pytest.mark.asyncio
async def test_get_client_context_assembles_sections():
    mock_db = MagicMock()
    mock_db.clients.find_one = AsyncMock(
        return_value={
            "_id": TEST_CLIENT_ID,
            "name": "Test Client",
            "industry": "Retail",
            "type": "product",
            "status": "active",
            "brandProfile": {"brandName": "Test", "oneLiner": "Great products"},
            "contact": {"email": "a@b.in"},
        }
    )
    mock_db.brand_kits.find_one = AsyncMock(
        return_value={"voice": "Bold", "colors": [{"name": "Blue", "hex": "#000"}]}
    )
    mock_db.assets.find = MagicMock(
        return_value=MagicMock(
            sort=MagicMock(
                return_value=MagicMock(
                    limit=MagicMock(return_value=MagicMock(to_list=AsyncMock(return_value=[])))
                )
            )
        )
    )
    mock_db.metrics.find = MagicMock(
        return_value=MagicMock(sort=MagicMock(return_value=MagicMock(to_list=AsyncMock(return_value=[]))))
    )
    mock_db.activities.find = MagicMock(
        return_value=MagicMock(
            sort=MagicMock(
                return_value=MagicMock(limit=MagicMock(return_value=MagicMock(to_list=AsyncMock(return_value=[]))))
            )
        )
    )

    ctx = await get_client_context(mock_db, str(TEST_CLIENT_ID))
    assert "Brand profile" in ctx
    assert "Test" in ctx
    assert "No recent metrics" in ctx or "Metrics summary" in ctx


@pytest.mark.asyncio
async def test_patch_client_brand_profile(client: AsyncClient, auth_override, mock_db):
    with patch(
        "app.routers.clients.assert_client_in_team",
        new_callable=AsyncMock,
        return_value={
            "_id": str(TEST_CLIENT_ID),
            "teamId": TEST_TEAM_ID,
            "brandProfile": {},
            "portalSettings": {},
        },
    ), patch("app.routers.clients.log_audit", new_callable=AsyncMock), patch(
        "app.routers.clients.get_doc_or_404",
        new_callable=AsyncMock,
        return_value={
            "_id": str(TEST_CLIENT_ID),
            "name": "Test",
            "industry": "Tech",
            "type": "service",
            "status": "active",
            "contact": {"email": "a@b.in", "phone": "", "whatsapp": ""},
            "brandProfile": {"brandName": "Updated Brand"},
        },
    ):
        mock_db.clients.update_one = AsyncMock()
        res = await client.patch(
            f"/api/clients/{TEST_CLIENT_ID}",
            json={"brandProfile": {"brandName": "Updated Brand", "oneLiner": "New pitch"}},
        )
    assert res.status_code == 200
    assert res.json()["brandProfile"]["brandName"] == "Updated Brand"


@pytest.mark.asyncio
async def test_analyze_asset_requires_manager(client: AsyncClient, mock_db):
    from app.dependencies.auth import get_current_user
    from app.main import app

    async def member_user():
        return {
            "_id": "user1",
            "teamId": TEST_TEAM_ID,
            "role": "member",
            "email": "member@test.in",
        }

    app.dependency_overrides[get_current_user] = member_user
    try:
        res = await client.post("/api/assets/abc/analyze")
        assert res.status_code == 403
    finally:
        app.dependency_overrides.pop(get_current_user, None)
