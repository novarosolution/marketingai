"""Tests for AI assistant command bar and proposals."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from app.services.ai_service import AgentResult
from tests.conftest import TEST_CLIENT_ID

CONV_ID = ObjectId()


@pytest.mark.asyncio
async def test_assistant_command_requires_auth(client: AsyncClient):
    from fastapi import HTTPException, status

    from app.dependencies.auth import get_current_user
    from app.main import app

    async def unauth():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )

    app.dependency_overrides[get_current_user] = unauth
    res = await client.post(
        "/api/ai/assistant/command",
        json={"message": "hello"},
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_assistant_command_mocked(
    client: AsyncClient, auth_override, mock_db
):
    conv_doc = {
        "_id": CONV_ID,
        "userId": auth_override["_id"],
        "title": "hello",
        "messages": [],
        "createdAt": datetime.now(UTC),
        "updatedAt": datetime.now(UTC),
    }
    mock_db.conversations.insert_one = AsyncMock(
        return_value=MagicMock(inserted_id=CONV_ID)
    )
    mock_db.conversations.update_one = AsyncMock()
    with patch(
        "app.routers.ai_assistant.get_doc_or_404",
        new_callable=AsyncMock,
        return_value=conv_doc,
    ), patch(
        "app.routers.ai_assistant.claude_invoke_available",
        return_value=True,
    ):
        with patch(
            "app.routers.ai_assistant.run_operations_agent",
            new_callable=AsyncMock,
        ) as mock_agent:
            mock_agent.return_value = (
                AgentResult(
                    reply="Spice&Co leads are stable this week.",
                    tools_used=["list_clients"],
                ),
                MagicMock(),
            )
            res = await client.post(
                "/api/ai/assistant/command",
                json={
                    "message": "How is Spice&Co doing?",
                    "clientId": str(TEST_CLIENT_ID),
                },
            )
    assert res.status_code == 200
    data = res.json()
    assert "reply" in data
    assert data["toolsUsed"] == ["list_clients"]


@pytest.mark.asyncio
async def test_proposals_list(client: AsyncClient, auth_override, mock_db):
    with patch(
        "app.routers.ai_proposals.paginate", new_callable=AsyncMock
    ) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get("/api/ai/proposals")
    assert res.status_code == 200
    assert "items" in res.json()


@pytest.mark.asyncio
async def test_briefing_latest_empty(
    client: AsyncClient, auth_override, mock_db
):
    mock_db.briefings.find_one = AsyncMock(return_value=None)
    res = await client.get(
        "/api/ai/assistant/briefing/latest",
        params={"clientId": str(TEST_CLIENT_ID)},
    )
    assert res.status_code == 200
    assert res.json() is None
