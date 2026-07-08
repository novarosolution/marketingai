"""White-label branding — agency settings, resolver, portal."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from bson import ObjectId
from httpx import AsyncClient

from app.models.agency_branding import AgencyBranding, validate_hex_color
from app.services.brand_resolver import resolve_client_branding
from tests.conftest import TEST_TEAM_ID, TEST_USER


def test_validate_hex_color_normalizes():
    assert validate_hex_color("#abc") == "#aabbcc"
    assert validate_hex_color("#2a6bff") == "#2a6bff"


def test_validate_hex_color_rejects():
    with pytest.raises(ValueError):
        validate_hex_color("blue")


@pytest.mark.asyncio
async def test_branding_settings_founder_only(client: AsyncClient, mock_db):
    from app.dependencies.auth import get_current_user
    from app.main import app

    app.dependency_overrides[get_current_user] = lambda: {**TEST_USER, "role": "member"}
    res = await client.get("/api/settings/branding")
    assert res.status_code == 403
    app.dependency_overrides[get_current_user] = lambda: TEST_USER


@pytest.mark.asyncio
async def test_get_branding_returns_defaults(client: AsyncClient, auth_override, mock_db):
    mock_db.teams.find_one = AsyncMock(return_value={"_id": TEST_TEAM_ID, "agencyBranding": {}})

    res = await client.get("/api/settings/branding")
    assert res.status_code == 200
    body = res.json()
    assert "productName" in body
    assert "primaryColor" in body
    assert body["hideVendorBranding"] is True


@pytest.mark.asyncio
async def test_update_branding_founder(client: AsyncClient, auth_override, mock_db):
    mock_db.teams.find_one = AsyncMock(return_value={"_id": TEST_TEAM_ID, "agencyBranding": {}})
    mock_db.teams.update_one = AsyncMock()
    mock_db.audit_logs.insert_one = AsyncMock()

    res = await client.put(
        "/api/settings/branding",
        json={
            "productName": "Acme Agency Hub",
            "primaryColor": "#ff5500",
            "accentColor": "#00ccaa",
            "supportEmail": "help@acme.in",
        },
    )
    assert res.status_code == 200
    assert res.json()["productName"] == "Acme Agency Hub"
    assert res.json()["primaryColor"] == "#ff5500"
    mock_db.teams.update_one.assert_called_once()


@pytest.mark.asyncio
async def test_public_agency_branding(client: AsyncClient, mock_db):
    mock_db.teams.find_one = AsyncMock(
        return_value={
            "_id": TEST_TEAM_ID,
            "agencyBranding": AgencyBranding(
                productName="Agency Pro",
                primaryColor="#112233",
                accentColor="#445566",
            ).model_dump(by_alias=True),
        }
    )

    res = await client.get("/api/public/branding/agency")
    assert res.status_code == 200
    assert res.json()["productName"] == "Agency Pro"


@pytest.mark.asyncio
async def test_client_branding_prefers_client_colors(auth_override, mock_db):
    client_id = ObjectId()
    mock_db.clients.find_one = AsyncMock(
        return_value={
            "_id": client_id,
            "teamId": TEST_TEAM_ID,
            "name": "Client Co",
            "portalSettings": {
                "branding": {
                    "brandName": "Client Co",
                    "logoUrl": "https://cdn.example/logo.png",
                    "accentColor": "#aa0000",
                    "secondaryColor": "#bb0000",
                }
            },
            "brandProfile": {},
        }
    )
    mock_db.teams.find_one = AsyncMock(
        return_value={
            "_id": TEST_TEAM_ID,
            "agencyBranding": {"productName": "Agency Name", "primaryColor": "#2a6bff"},
        }
    )

    bundle = await resolve_client_branding(mock_db, client_id=str(client_id))
    assert bundle.brand_name == "Client Co"
    assert bundle.primary_color == "#aa0000"
    assert bundle.logo_url == "https://cdn.example/logo.png"
    assert bundle.product_name == "Agency Name"
    assert bundle.source == "client"


@pytest.mark.asyncio
async def test_portal_public_branding_endpoint(client: AsyncClient, mock_db):
    cid = ObjectId()
    mock_db.clients.find_one = AsyncMock(
        side_effect=[
            {
                "_id": cid,
                "teamId": TEST_TEAM_ID,
                "name": "Portal Client",
                "portalSettings": {
                    "slug": "portal-client",
                    "enabled": True,
                    "branding": {"brandName": "Portal Client", "accentColor": "#123456"},
                },
            },
            {
                "_id": cid,
                "teamId": TEST_TEAM_ID,
                "name": "Portal Client",
                "portalSettings": {
                    "slug": "portal-client",
                    "enabled": True,
                    "branding": {"brandName": "Portal Client", "accentColor": "#123456"},
                },
            },
        ]
    )
    mock_db.teams.find_one = AsyncMock(return_value={"_id": TEST_TEAM_ID, "agencyBranding": {}})

    res = await client.get("/api/public/portal/branding?slug=portal-client")
    assert res.status_code == 200
    body = res.json()
    assert body["brandName"] == "Portal Client"
    assert body["accentColor"] == "#123456"
