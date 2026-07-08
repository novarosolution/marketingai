"""Brain Analytics & ROI tests."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from bson import ObjectId

from app.models.common import utc_now
from app.services.brain.analytics import (
    brain_analytics,
    export_analytics_csv,
    parse_analytics_range,
)
from app.services.brain.knowledge import store_knowledge
from tests.fake_mongo import FakeDB


@pytest.fixture
def brain_db():
    return FakeDB()


@pytest.mark.asyncio
async def test_analytics_summary_and_gaps(brain_db):
    team_id = ObjectId()
    client_id = ObjectId()
    now = utc_now()

    await store_knowledge(brain_db, team_id=team_id, question="Q1", answer="A1", quality="accepted")
    await store_knowledge(
        brain_db,
        team_id=team_id,
        client_id=str(client_id),
        question="Q2",
        answer="A2",
        quality="accepted",
    )

    await brain_db.brain_interactions.insert_one(
        {
            "teamId": team_id,
            "clientId": client_id,
            "route": "brain",
            "externalCall": False,
            "feature": "caption",
            "provider": "novaro_brain",
            "latencyMs": 120,
            "userAction": "accepted",
            "createdAt": now,
        }
    )
    await brain_db.brain_interactions.insert_one(
        {
            "teamId": team_id,
            "clientId": client_id,
            "route": "premium",
            "externalCall": True,
            "feature": "strategy",
            "provider": "groq",
            "model": "llama",
            "latencyMs": 2400,
            "userAction": "rejected",
            "createdAt": now,
        }
    )
    await brain_db.brain_interactions.insert_one(
        {
            "teamId": team_id,
            "route": "premium",
            "externalCall": True,
            "feature": "strategy",
            "provider": "groq",
            "latencyMs": 1800,
            "userAction": "none",
            "createdAt": now - timedelta(days=2),
        }
    )

    await brain_db.clients.insert_one(
        {"_id": client_id, "teamId": team_id, "name": "Demo Client"}
    )

    data = await brain_analytics(brain_db, team_id, range_key="30d")
    summary = data["summary"]
    assert summary["knowledgeEntries"] == 2
    assert summary["totalInteractions"] == 3
    assert summary["brainAnswered"] == 1
    assert summary["brainPct"] == pytest.approx(33.3, abs=0.2)
    assert summary["estimatedSavingsInr"] == pytest.approx(0.45, abs=0.01)
    assert len(data["trend"]) >= 1
    assert data["knowledgeGaps"][0]["feature"] == "strategy"
    assert data["latencyBySource"]
    assert any(c["clientName"] == "Demo Client" for c in data["byClient"])
    assert data["acceptanceByFeature"]


@pytest.mark.asyncio
async def test_analytics_client_filter(brain_db):
    team_id = ObjectId()
    client_a = ObjectId()
    client_b = ObjectId()
    now = utc_now()

    await brain_db.brain_interactions.insert_one(
        {
            "teamId": team_id,
            "clientId": client_a,
            "route": "brain",
            "feature": "email",
            "createdAt": now,
        }
    )
    await brain_db.brain_interactions.insert_one(
        {
            "teamId": team_id,
            "clientId": client_b,
            "route": "premium",
            "feature": "seo",
            "createdAt": now,
        }
    )

    all_data = await brain_analytics(brain_db, team_id, range_key="7d")
    filtered = await brain_analytics(brain_db, team_id, range_key="7d", client_id=str(client_a))

    assert all_data["summary"]["totalInteractions"] == 2
    assert filtered["summary"]["totalInteractions"] == 1
    assert filtered["summary"]["brainAnswered"] == 1


def test_export_csv_contains_summary():
    sample = {
        "range": "30d",
        "dateFrom": "2026-01-01",
        "dateTo": "2026-01-30",
        "clientId": None,
        "summary": {"knowledgeEntries": 5, "brainPct": 40.0},
        "trend": [{"date": "2026-01-01", "knowledgeEntries": 5, "brainPct": 40, "brainAnswered": 2, "externalEscalated": 3, "externalCallsSaved": 2, "estimatedSavingsInr": 0.9}],
        "knowledgeGaps": [{"feature": "strategy", "escalations": 3, "escalationPct": 60}],
        "acceptanceByFeature": [],
        "latencyBySource": [],
        "byClient": [],
    }
    csv_text = export_analytics_csv(sample)
    assert "knowledgeEntries" in csv_text
    assert "strategy" in csv_text


def test_parse_analytics_range():
    start, end, bucket = parse_analytics_range("90d")
    assert bucket == 7
    assert start < end
