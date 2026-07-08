"""Shared pytest fixtures."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import ASGITransport, AsyncClient

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.main import app

TEST_USER_ID = ObjectId()
TEST_TEAM_ID = ObjectId()
TEST_CLIENT_ID = ObjectId()

TEST_USER = {
    "_id": TEST_USER_ID,
    "email": "test@novaro.in",
    "name": "Test User",
    "role": "founder",
    "teamId": TEST_TEAM_ID,
}


@pytest.fixture(autouse=True)
def disable_bedrock_prefer_by_default(monkeypatch):
    """Keep legacy cascade tests stable; opt-in to AWS-first in dedicated tests."""
    from app.config import settings

    monkeypatch.setattr(settings, "bedrock_prefer_over_claude", False)


@pytest.fixture(autouse=True)
def disable_brain_by_default(monkeypatch):
    """Keep legacy cascade tests stable; brain tests opt in."""
    from app.config import settings

    monkeypatch.setattr(settings, "brain_enabled", False)


@pytest.fixture(autouse=True)
def mock_billing_limits():
    """Skip SaaS usage limits in router tests unless explicitly testing billing."""
    with (
        patch("app.services.billing.check_usage_limits", new_callable=AsyncMock),
        patch("app.services.billing.check_client_resource_limits", new_callable=AsyncMock),
        patch("app.services.sub_account_usage.check_sub_account_limit", new_callable=AsyncMock),
        patch("app.services.sub_account_usage.sub_account_id_for_client", new_callable=AsyncMock, return_value=None),
    ):
        yield


@pytest.fixture(autouse=True)
def mock_lifecycle():
    """Avoid real MongoDB / scheduler during tests."""
    with (
        patch("app.main.connect_db", new_callable=AsyncMock),
        patch("app.main.close_db", new_callable=AsyncMock),
        patch("app.main.scheduler") as sched,
    ):
        sched.start = MagicMock()
        sched.shutdown = MagicMock()
        sched.add_job = MagicMock()
        yield


@pytest.fixture(autouse=True)
def mock_db():
    """Provide a mock MongoDB for routes that depend on get_db."""
    mock = MagicMock()

    async def get_db_override():
        yield mock

    app.dependency_overrides[get_db] = get_db_override
    yield mock


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def auth_override():
    app.dependency_overrides[get_current_user] = lambda: TEST_USER
    yield TEST_USER


@pytest.fixture
async def client(auth_override):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


SAMPLE_OVERVIEW = {
    "clientId": str(TEST_CLIENT_ID),
    "range": "30d",
    "dataSource": "seeded",
    "kpis": {
        "roas": 3.2,
        "leads": 120,
        "conversions": 24,
        "conversionRate": 20.0,
        "spend": 50000.0,
        "revenue": 160000.0,
        "budget": 60000.0,
        "spendVsBudget": 83.3,
    },
    "deltas": {
        "roas": 5.0,
        "leads": 10.0,
        "conversionRate": 2.0,
        "spend": -3.0,
        "revenue": 12.0,
    },
}


@pytest.fixture
def mock_analytics():
    with patch("app.routers.analytics.analytics_service") as svc:
        svc.get_overview = AsyncMock(return_value=SAMPLE_OVERVIEW)
        svc.get_timeseries = AsyncMock(
            return_value={
                "clientId": str(TEST_CLIENT_ID),
                "metric": "leads",
                "range": "30d",
                "series": [{"date": "2026-06-01", "value": 10}],
            }
        )
        svc.get_channels = AsyncMock(
            return_value={
                "clientId": str(TEST_CLIENT_ID),
                "range": "30d",
                "channels": [
                    {
                        "channel": "meta",
                        "spend": 30000,
                        "revenue": 90000,
                        "leads": 80,
                        "conversions": 16,
                        "roas": 3.0,
                    }
                ],
            }
        )
        svc.get_funnel = AsyncMock(
            return_value={
                "clientId": str(TEST_CLIENT_ID),
                "range": "30d",
                "funnel": [
                    {"stage": "reach", "value": 10000, "rate": 100.0},
                    {"stage": "leads", "value": 120, "rate": 1.2},
                ],
            }
        )
        svc.get_sources = AsyncMock(
            return_value={
                "clientId": str(TEST_CLIENT_ID),
                "range": "30d",
                "sources": [{"source": "instagram", "clicks": 500, "share": 45.0}],
            }
        )
        yield svc
