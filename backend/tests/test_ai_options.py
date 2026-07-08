"""AI options catalog — all providers, creation types, capabilities."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_ai_options_returns_full_catalog(client: AsyncClient, auth_override):
    res = await client.get("/api/settings/ai/options")
    assert res.status_code == 200
    body = res.json()

    assert body["summary"]["capabilityCount"] >= 40
    assert len(body["providers"]) >= 8
    assert len(body["creationTypes"]) >= 6

    kinds = {c["id"] for c in body["creationTypes"]}
    assert "text" in kinds
    assert "image" in kinds
    assert "audio" in kinds

    image_cap = next(c for c in body["capabilities"] if c["id"] == "image_gen")
    assert image_cap["creationKind"] == "image"
    assert "generate-image" in image_cap["endpoint"]

    pollinations = next(p for p in body["providers"] if p["id"] == "pollinations")
    assert pollinations["keyless"] is True
    assert pollinations["status"] == "LIVE"

    assert any(e["envKey"].startswith("ANTHROPIC") for e in body["envChecklist"])


@pytest.mark.asyncio
async def test_ai_options_requires_manager(client: AsyncClient, mock_db):
    from app.dependencies.auth import get_current_user
    from app.main import app

    from tests.conftest import TEST_USER

    app.dependency_overrides[get_current_user] = lambda: {**TEST_USER, "role": "member"}
    res = await client.get("/api/settings/ai/options")
    assert res.status_code == 403
    app.dependency_overrides[get_current_user] = lambda: TEST_USER
