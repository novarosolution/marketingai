"""SEO router tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID


@pytest.mark.asyncio
async def test_list_keywords(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.seo.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get(f"/api/seo/keywords?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_seo_audit(client: AsyncClient, auth_override):
    with patch(
        "app.routers.seo.audit_url",
        new_callable=AsyncMock,
        return_value={
            "url": "https://example.com",
            "score": 85,
            "title": "Example",
            "metaDescription": "Desc",
            "h1Count": 1,
            "issues": [],
            "checks": {},
        },
    ):
        res = await client.post(
            "/api/seo/audit",
            json={"clientId": str(TEST_CLIENT_ID), "url": "https://example.com"},
        )
    assert res.status_code == 200
    assert res.json()["score"] == 85


@pytest.mark.asyncio
async def test_gbp_profile(client: AsyncClient, auth_override, mock_db):
    oid = ObjectId()
    with patch(
        "app.routers.seo.get_or_create_profile",
        new_callable=AsyncMock,
        return_value={
            "_id": oid,
            "clientId": TEST_CLIENT_ID,
            "gbpAccountId": "acc-1",
            "locationName": "Test",
            "posts": [],
            "reviews": [],
            "insights": {"views": 100, "searches": 50, "actions": 10, "period": "28d"},
            "updatedAt": datetime.now(UTC),
        },
    ):
        res = await client.get(f"/api/seo/gbp/profile?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200
