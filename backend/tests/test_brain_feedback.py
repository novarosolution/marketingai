"""AI feedback loop — signals, knowledge promotion, acceptance routing."""

from __future__ import annotations

from bson import ObjectId

import pytest

from app.services.brain.interactions import (
    apply_feedback,
    log_interaction,
    reorder_providers_by_acceptance,
)
from app.services.brain.knowledge import store_knowledge
from app.services.brain.router import try_brain_answer
from app.config import settings
from tests.fake_mongo import FakeDB


@pytest.fixture
def brain_db():
    return FakeDB()


@pytest.fixture
def enable_brain(monkeypatch):
    monkeypatch.setattr(settings, "brain_enabled", True)
    monkeypatch.setattr(settings, "brain_confidence_threshold", 0.5)


@pytest.mark.asyncio
async def test_accepted_feedback_stores_good_knowledge(brain_db):
    team_id = ObjectId()
    iid = await log_interaction(
        brain_db,
        team_id=team_id,
        feature="caption",
        prompt="Write a caption about summer sale",
        response="Summer sale — 20% off!",
        route="premium",
        provider="groq",
        model="llama",
    )
    result = await apply_feedback(brain_db, interaction_id=iid, action="accepted")
    assert result["ok"] is True
    assert result["knowledgeId"]

    kid = result["knowledgeId"]
    entry = await brain_db.brain_knowledge.find_one({"_id": ObjectId(kid)})
    assert entry["quality"] == "accepted"
    assert entry["answer"] == "Summer sale — 20% off!"
    assert entry["verified"] is True

    interaction = await brain_db.brain_interactions.find_one({"_id": ObjectId(iid)})
    assert interaction["userAction"] == "accepted"


@pytest.mark.asyncio
async def test_edited_feedback_captures_original_and_preferred(brain_db):
    team_id = ObjectId()
    original = "Post 2 times per week on Instagram."
    corrected = "Post 4–5 Reels per week plus 2–3 static posts for local businesses."
    question = "What Instagram posting frequency works for a local gym in India?"

    iid = await log_interaction(
        brain_db,
        team_id=team_id,
        feature="social",
        prompt=question,
        response=original,
        route="premium",
        provider="gemini",
    )
    result = await apply_feedback(
        brain_db,
        interaction_id=iid,
        action="edited",
        edited_response=corrected,
    )
    assert result["ok"] is True

    interaction = await brain_db.brain_interactions.find_one({"_id": ObjectId(iid)})
    assert interaction["originalResponse"] == original
    assert interaction["response"] == corrected
    assert interaction["editedResponse"] == corrected
    assert interaction["userAction"] == "edited"

    entry = await brain_db.brain_knowledge.find_one({"_id": ObjectId(result["knowledgeId"])})
    assert entry["answer"] == corrected
    assert entry["quality"] == "edited"
    assert entry["score"] >= 1.5


@pytest.mark.asyncio
async def test_edited_answer_retrieved_by_brain(brain_db, enable_brain):
    team_id = ObjectId()
    question = "What Instagram posting frequency works for a local gym in India?"
    original = "Post 2 times per week."
    corrected = "Post 4–5 Reels per week plus 2–3 static posts for local gyms in India."

    iid = await log_interaction(
        brain_db,
        team_id=team_id,
        feature="social",
        prompt=question,
        response=original,
        route="premium",
        provider="groq",
    )
    await apply_feedback(
        brain_db,
        interaction_id=iid,
        action="edited",
        edited_response=corrected,
    )

    hit = await try_brain_answer(
        brain_db,
        team_id=team_id,
        prompt=question,
        feature="social",
    )
    assert hit is not None
    text, trace = hit
    assert corrected in text
    assert trace["mode"] == "brain"


@pytest.mark.asyncio
async def test_rejected_feedback_marks_bad(brain_db):
    team_id = ObjectId()
    kid = await store_knowledge(
        brain_db,
        team_id=team_id,
        question="Bad answer test",
        answer="Wrong generic fluff.",
        kind="qa",
        quality="accepted",
    )
    iid = await log_interaction(
        brain_db,
        team_id=team_id,
        feature="email",
        prompt="Bad answer test",
        response="Wrong generic fluff.",
        route="premium",
        provider="groq",
        knowledge_id=kid,
    )
    result = await apply_feedback(
        brain_db,
        interaction_id=iid,
        action="rejected",
        reject_reason="too-generic",
    )
    assert result["ok"] is True
    assert result["quality"] == "rejected"

    entry = await brain_db.brain_knowledge.find_one({"_id": ObjectId(kid)})
    assert entry["quality"] == "rejected"
    assert entry["score"] <= 0.2

    interaction = await brain_db.brain_interactions.find_one({"_id": ObjectId(iid)})
    assert interaction["rejectReason"] == "too-generic"


def test_reorder_providers_by_acceptance():
    base = ["groq", "gemini", "bedrock"]
    rates = [
        {"feature": "email", "provider": "gemini", "acceptanceRate": 0.9, "total": 10},
        {"feature": "email", "provider": "groq", "acceptanceRate": 0.4, "total": 8},
        {"feature": "email", "provider": "bedrock", "acceptanceRate": 0.6, "total": 5},
    ]
    ordered = reorder_providers_by_acceptance(base, rates, "email")
    assert ordered[0] == "gemini"
    assert ordered.index("groq") > ordered.index("gemini")
