"""Novaro Brain admin API tests."""

from __future__ import annotations

import pytest
from bson import ObjectId

from app.services.brain.admin import (
    dashboard_stats,
    edit_entry,
    import_text_knowledge,
    query_knowledge,
)
from app.services.brain.knowledge import delete_knowledge, store_knowledge
from app.services.brain.search import best_brain_match
from tests.fake_mongo import FakeDB


@pytest.fixture
def brain_db():
    return FakeDB()


@pytest.mark.asyncio
async def test_edit_reembeds_and_improves_match(brain_db):
    team_id = ObjectId()
    question = "What is the Novaro admin test question for ROAS?"
    kid = await store_knowledge(
        brain_db,
        team_id=team_id,
        question=question,
        answer="Old wrong answer about ROAS",
        kind="qa",
        quality="accepted",
    )
    await edit_entry(
        brain_db,
        team_id=team_id,
        entry_id=kid,
        user_id=ObjectId(),
        answer="ROAS above 3.0 is healthy for Meta lead gen in India.",
        note="Corrected by founder",
    )
    doc = brain_db.brain_knowledge.docs[kid]
    assert doc["quality"] == "edited"
    assert doc["verified"] is True
    assert "healthy" in doc["answer"]
    assert doc.get("embedding")

    match = await best_brain_match(brain_db, team_id=team_id, query=question, threshold=0.5)
    assert match is not None
    assert "healthy" in match.answer


@pytest.mark.asyncio
async def test_delete_removes_from_search(brain_db):
    team_id = ObjectId()
    kid = await store_knowledge(
        brain_db,
        team_id=team_id,
        question="Delete me from brain search test",
        answer="Temporary",
        quality="accepted",
    )
    await delete_knowledge(brain_db, kid)
    match = await best_brain_match(
        brain_db, team_id=team_id, query="Delete me from brain search test", threshold=0.1
    )
    assert match is None


@pytest.mark.asyncio
async def test_manual_knowledge_retrievable(brain_db):
    team_id = ObjectId()
    await store_knowledge(
        brain_db,
        team_id=team_id,
        question="Manual brand rule: always mention DPDP consent?",
        answer="Yes — always note DPDP consent on WhatsApp broadcasts.",
        kind="brand",
        quality="accepted",
        verified=True,
        manual=True,
    )
    match = await best_brain_match(
        brain_db,
        team_id=team_id,
        query="Manual brand rule: always mention DPDP consent?",
        threshold=0.5,
    )
    assert match is not None
    assert "DPDP" in match.answer


@pytest.mark.asyncio
async def test_dashboard_stats_compute(brain_db):
    team_id = ObjectId()
    await store_knowledge(brain_db, team_id=team_id, question="Q1", answer="A1", quality="accepted")
    await store_knowledge(brain_db, team_id=team_id, question="Q2", answer="A2", quality="pending")
    await brain_db.brain_interactions.insert_one(
        {"teamId": team_id, "route": "brain", "externalCall": False, "feature": "caption"}
    )
    await brain_db.brain_interactions.insert_one(
        {"teamId": team_id, "route": "premium", "externalCall": True, "feature": "strategy"}
    )
    stats = await dashboard_stats(brain_db, team_id)
    assert stats["knowledgeEntries"] == 2
    assert stats["brainAnswered"] == 1
    assert stats["totalInteractions"] == 2
    assert stats["brainPct"] == 50.0


@pytest.mark.asyncio
async def test_import_and_keyword_search(brain_db):
    team_id = ObjectId()
    added = await import_text_knowledge(
        brain_db,
        team_id=team_id,
        text="What is CPL?\nCost per lead — total ad spend divided by leads.\n\nWhat is CTR?\nClick-through rate.",
    )
    assert added >= 2
    result = await query_knowledge(brain_db, team_id=team_id, q="CPL", search_mode="keyword")
    assert result["total"] >= 1
    assert any("CPL" in i["question"] for i in result["items"])
