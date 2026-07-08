"""Settings AI endpoints — RBAC, providers, demo cascade."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID, TEST_TEAM_ID, TEST_USER


@pytest.mark.asyncio
async def test_ai_providers_returns_status_table(client: AsyncClient, auth_override):
    res = await client.get("/api/settings/ai/providers")
    assert res.status_code == 200
    rows = res.json()
    assert any(r["provider"] == "pollinations" and r["status"] == "LIVE" for r in rows)
    assert any(r["type"] == "text" for r in rows)


@pytest.mark.asyncio
async def test_demo_draft_finalize_returns_trace(client: AsyncClient, auth_override, mock_db):
    sahaj = {
        "_id": TEST_CLIENT_ID,
        "teamId": TEST_TEAM_ID,
        "status": "active",
        "name": "Sahaj Clinic",
        "brandProfile": {"brandName": "Sahaj Clinic", "voice": {"doSay": ["doctor-led"]}},
    }
    mock_db.clients.find_one = AsyncMock(return_value=sahaj)
    mock_db.teams.find_one = AsyncMock(return_value={"_id": TEST_TEAM_ID, "aiSettings": {}})
    mock_db.ai_model_calls.insert_one = AsyncMock()
    mock_db.audit_logs.insert_one = AsyncMock()
    mock_db.ai_model_calls.aggregate = MagicMock(
        return_value=MagicMock(to_list=AsyncMock(return_value=[]))
    )

    draft_trace = {
        "feature": "email",
        "mode": "draft+finalize",
        "draftProvider": "groq",
        "finalProvider": "claude",
        "cached": False,
    }

    with patch(
        "app.routers.settings.prepare_client_ai",
        new_callable=AsyncMock,
    ) as prep, patch(
        "app.routers.settings.cascade_generate_text",
        new_callable=AsyncMock,
        return_value=(
            "Book your doctor-led Seasonal Detox Program — warm care in Pune.",
            draft_trace,
        ),
    ):
        from app.services.ai_client_context import ClientAIPackage, extract_context_used

        ctx = extract_context_used(sahaj)
        prep.return_value = ClientAIPackage(str(TEST_CLIENT_ID), "KB", ctx)

        res = await client.post("/api/settings/ai/demo-draft-finalize")

    assert res.status_code == 200
    body = res.json()
    assert body["trace"]["mode"] == "draft+finalize"
    assert body["trace"]["draftProvider"] == "groq"
    assert "doctor-led" in body["output"]
    assert "human approves" in body["safetyNote"].lower()
