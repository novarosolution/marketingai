"""Predictive intelligence — engine, drafts, and API."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from bson import ObjectId

from app.services.predictions.drafts import create_draft_from_prediction
from app.services.predictions.engine import (
    compute_churn_signals,
    predict_ads,
    predict_deals,
    predict_lead_score,
    predict_send_time,
)
from app.services.predictions.narrative import enrich_prediction_narrative
from app.models.predictions import DraftActionRequest
from tests.fake_mongo import FakeDB


@pytest.fixture
def db():
    return FakeDB()


@pytest.fixture
def team_id():
    return ObjectId()


@pytest.fixture
def client_id():
    return ObjectId()


@pytest.fixture
def contact_id():
    return ObjectId()


@pytest.fixture
def manager_user(team_id):
    return {"_id": ObjectId(), "teamId": team_id, "role": "manager", "name": "Manager"}


async def _seed_client(db, client_id, team_id=None):
    sub_id = ObjectId()
    await db.sub_accounts.insert_one({"_id": sub_id, "teamId": team_id or ObjectId(), "name": "Main"})
    await db.clients.insert_one(
        {"_id": client_id, "subAccountId": sub_id, "name": "Demo Client", "status": "active"}
    )
    return sub_id


@pytest.mark.asyncio
async def test_lead_score_prediction_with_reasons(db, client_id, contact_id):
    await _seed_client(db, client_id)
    now = datetime.now(UTC)
    await db.contacts.insert_one(
        {
            "_id": contact_id,
            "clientId": client_id,
            "name": "Priya Shah",
            "score": 42,
            "lifecycleStage": "mql",
            "lastActivityAt": now - timedelta(days=2),
        }
    )
    await db.activities.insert_many(
        [
            {
                "contactId": contact_id,
                "type": "call",
                "body": "Discovery call",
                "createdAt": now - timedelta(days=1),
            },
            {
                "contactId": contact_id,
                "type": "meeting",
                "body": "Demo",
                "createdAt": now - timedelta(days=2),
            },
        ]
    )

    pred = await predict_lead_score(db, str(contact_id))
    assert pred.is_estimate is True
    assert pred.predictive_score >= pred.current_score
    assert len(pred.reasons) >= 2
    assert pred.suggested_action is not None
    assert pred.suggested_action.proposal_kind == "save_task_draft"


@pytest.mark.asyncio
async def test_deal_win_probability_and_at_risk(db, client_id):
    await _seed_client(db, client_id)
    pipeline_id = ObjectId()
    await db.pipelines.insert_one(
        {
            "_id": pipeline_id,
            "clientId": client_id,
            "name": "Sales",
            "stages": ["lead", "qualified", "proposal", "negotiation", "won"],
        }
    )
    stale = datetime.now(UTC) - timedelta(days=30)
    await db.deals.insert_one(
        {
            "_id": ObjectId(),
            "clientId": client_id,
            "pipelineId": pipeline_id,
            "title": "Big deal",
            "value": 80000,
            "stage": "qualified",
            "status": "open",
            "probability": 40,
            "expectedClose": (datetime.now(UTC).date() - timedelta(days=5)).isoformat(),
            "stageChangedAt": stale,
        }
    )

    result = await predict_deals(db, str(client_id))
    assert result.is_estimate is True
    assert len(result.items) == 1
    deal = result.items[0]
    assert deal.at_risk is True
    assert deal.win_probability < 60
    assert any("close" in r.lower() or "stuck" in r.lower() for r in deal.reasons)


@pytest.mark.asyncio
async def test_churn_signals(db, client_id):
    await _seed_client(db, client_id)
    await db.invoices.insert_one(
        {"clientId": client_id, "status": "overdue", "amount": 5000}
    )
    signals = await compute_churn_signals(db, str(client_id))
    assert 5 <= signals["churnRiskPct"] <= 95
    assert any("invoice" in r.lower() for r in signals["reasons"])


@pytest.mark.asyncio
async def test_send_time_email_defaults(db, client_id):
    await _seed_client(db, client_id)
    pred = await predict_send_time(db, str(client_id), "email")
    assert pred.is_estimate is True
    assert len(pred.windows) >= 1
    assert pred.timezone == "Asia/Kolkata"


@pytest.mark.asyncio
async def test_ads_forecast(db, client_id):
    await _seed_client(db, client_id)
    await db.ad_campaigns.insert_one(
        {
            "clientId": client_id,
            "name": "Meta lead gen",
            "status": "active",
            "dailyBudget": 3000,
            "spend": 12000,
            "startDate": datetime.now(UTC).date().replace(day=1).isoformat(),
            "roas": 1.1,
        }
    )
    pred = await predict_ads(db, str(client_id))
    assert pred.is_estimate is True
    assert pred.total_forecast_spend_7d > 0
    assert len(pred.campaigns) == 1


@pytest.mark.asyncio
async def test_draft_action_creates_proposal(db, client_id, contact_id, manager_user):
    await _seed_client(db, client_id)
    await db.contacts.insert_one(
        {
            "_id": contact_id,
            "clientId": client_id,
            "name": "Lead",
            "score": 30,
            "lifecycleStage": "lead",
        }
    )
    resp = await create_draft_from_prediction(
        db,
        user=manager_user,
        payload=DraftActionRequest(
            clientId=str(client_id),
            predictionKind="lead_score",
            entityId=str(contact_id),
        ),
    )
    assert resp.status == "pending"
    assert resp.proposal_id
    doc = await db.ai_proposals.find_one({"_id": ObjectId(resp.proposal_id)})
    assert doc is not None
    assert doc["source"] == "predictions"
    assert doc["action"]["kind"] == "save_task_draft"


@pytest.mark.asyncio
async def test_narrative_heuristic_without_llm(db, client_id, contact_id, team_id):
    await _seed_client(db, client_id, team_id)
    await db.contacts.insert_one(
        {"_id": contact_id, "clientId": client_id, "name": "X", "score": 10, "lifecycleStage": "lead"}
    )
    pred = await predict_lead_score(db, str(contact_id))
    enriched = await enrich_prediction_narrative(
        db,
        team_id=team_id,
        client_id=str(client_id),
        user_id=ObjectId(),
        prediction=pred,
        skip_llm=True,
    )
    assert enriched.pattern_summary.startswith("Pattern signals")
    assert enriched.is_estimate is True
