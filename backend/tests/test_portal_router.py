"""Portal router tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_public_portal_branding_not_found(client: AsyncClient, mock_db):
    with patch(
        "app.services.portal_branding.resolve_portal_branding",
        new_callable=AsyncMock,
        return_value=None,
    ):
        res = await client.get("/api/public/portal/branding?slug=missing")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_portal_invoices_requires_auth(client: AsyncClient, mock_db):
    res = await client.get("/api/portal/invoices")
    assert res.status_code == 401
