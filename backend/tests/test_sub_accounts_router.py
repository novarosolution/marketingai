"""Sub-accounts and clone tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import TEST_TEAM_ID


@pytest.mark.asyncio
async def test_list_sub_accounts(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.sub_accounts.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get("/api/sub-accounts")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_agency_overview(client: AsyncClient, auth_override, mock_db):
    with patch(
        "app.routers.sub_accounts.get_agency_overview",
        new_callable=AsyncMock,
        return_value={
            "subAccountId": "abc",
            "subAccountName": "Test",
            "totalSpend": 0,
            "totalLeads": 0,
            "totalMrr": 0,
            "clientCount": 0,
            "avgHealthScore": 0,
            "clients": [],
        },
    ), patch(
        "app.routers.sub_accounts.get_doc_or_404",
        new_callable=AsyncMock,
        return_value={"_id": "abc", "teamId": TEST_TEAM_ID, "name": "Test"},
    ):
        res = await client.get("/api/sub-accounts/abc/overview")
    assert res.status_code == 200
