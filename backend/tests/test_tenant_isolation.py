"""Multi-tenant isolation — users must not access other teams' clients."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from bson import ObjectId
from httpx import AsyncClient

from app.dependencies.auth import get_current_user
from app.main import app

TEAM_A = ObjectId()
TEAM_B = ObjectId()
SUB_A = ObjectId()
SUB_B = ObjectId()
CLIENT_A = ObjectId()
CLIENT_B = ObjectId()
USER_A_ID = ObjectId()

USER_A = {
    "_id": USER_A_ID,
    "email": "team-a@novaro.in",
    "name": "Team A Founder",
    "role": "founder",
    "teamId": TEAM_A,
}

CLIENT_B_DOC = {
    "_id": CLIENT_B,
    "name": "Other Team Client",
    "subAccountId": SUB_B,
    "teamId": TEAM_B,
    "industry": "Retail",
    "type": "product",
    "status": "active",
    "contact": {"email": "x@example.com", "phone": "", "whatsapp": ""},
    "createdAt": "2026-01-01T00:00:00Z",
}


@pytest.mark.asyncio
async def test_user_cannot_get_other_teams_client(client: AsyncClient, mock_db):
    app.dependency_overrides[get_current_user] = lambda: USER_A

    mock_db.sub_accounts.distinct = AsyncMock(return_value=[SUB_A])
    mock_db.clients.find_one = AsyncMock(return_value=CLIENT_B_DOC)

    res = await client.get(f"/api/clients/{CLIENT_B}")

    assert res.status_code == 404
    assert res.json()["detail"] == "Client not found"


@pytest.mark.asyncio
async def test_user_can_get_own_teams_client(client: AsyncClient, mock_db):
    app.dependency_overrides[get_current_user] = lambda: USER_A

    client_doc = {
        **CLIENT_B_DOC,
        "_id": CLIENT_A,
        "subAccountId": SUB_A,
        "teamId": TEAM_A,
        "name": "My Client",
    }
    mock_db.sub_accounts.distinct = AsyncMock(return_value=[SUB_A])
    mock_db.clients.find_one = AsyncMock(return_value=client_doc)

    res = await client.get(f"/api/clients/{CLIENT_A}")

    assert res.status_code == 200
    assert res.json()["name"] == "My Client"


@pytest.mark.asyncio
async def test_list_clients_scoped_to_team_sub_accounts(client: AsyncClient, mock_db):
    from unittest.mock import patch

    app.dependency_overrides[get_current_user] = lambda: USER_A

    mock_db.sub_accounts.distinct = AsyncMock(return_value=[SUB_A])

    with patch("app.routers.clients.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get("/api/clients", params={"pageSize": 20})

    assert res.status_code == 200
    paginate.assert_awaited_once()
    call_query = paginate.await_args.args[1]
    assert call_query["subAccountId"] == {"$in": [SUB_A]}
