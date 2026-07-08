"""Novaro Brain — routing, storage, and web cache tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from bson import ObjectId

from app.config import settings
from app.services.brain.knowledge import store_knowledge
from app.services.brain.rag import build_rag_context
from app.services.brain.router import brain_wrap_cascade, try_brain_answer
from app.services.brain.web_research import get_cached_web_context, search_web_and_cache
from tests.fake_mongo import FakeDB


@pytest.fixture
def brain_db():
    return FakeDB()


@pytest.fixture
def enable_brain(monkeypatch):
    monkeypatch.setattr(settings, "brain_enabled", True)
    monkeypatch.setattr(settings, "brain_confidence_threshold", 0.5)


@pytest.mark.asyncio
async def test_brain_answers_from_stored_knowledge(brain_db, enable_brain):
    team_id = ObjectId()
    question = "What is a good Instagram posting frequency for a local service business in India?"
    answer = "Post 4–5 Reels per week plus 2–3 static posts."

    await store_knowledge(
        brain_db,
        team_id=team_id,
        question=question,
        answer=answer,
        kind="marketing",
        quality="accepted",
    )

    hit = await try_brain_answer(
        brain_db,
        team_id=team_id,
        prompt=question,
        feature="social",
    )
    assert hit is not None
    text, trace = hit
    assert answer in text
    assert trace["mode"] == "brain"
    assert trace["finalProvider"] == "novaro_brain"
    assert trace.get("brainConfidence", 0) >= 0.5
    assert trace.get("externalCall") is False


@pytest.mark.asyncio
async def test_brain_escalates_when_not_confident(brain_db, enable_brain):
    team_id = ObjectId()
    await store_knowledge(
        brain_db,
        team_id=team_id,
        question="Unrelated topic about plumbing",
        answer="Fix leaks quickly.",
        kind="qa",
        quality="accepted",
    )

    with patch(
        "app.services.brain.router.try_brain_answer",
        new_callable=AsyncMock,
        return_value=None,
    ), patch(
        "app.services.brain.rag.build_rag_context",
        new_callable=AsyncMock,
        return_value=("", []),
    ), patch(
        "app.services.ai_cascade.cascade_generate_text",
        new_callable=AsyncMock,
        return_value=("Escalated answer", {"mode": "free-only", "finalProvider": "groq", "finalModel": "llama"}),
    ) as cascade:
        text, trace = await brain_wrap_cascade(
            brain_db,
            "Explain quantum chromodynamics in marketing terms",
            feature="caption",
            team_id=team_id,
        )

    cascade.assert_awaited_once()
    assert text == "Escalated answer"
    assert trace.get("brainStored") is True
    assert trace.get("externalCall") is True


@pytest.mark.asyncio
async def test_brain_stores_new_answer_after_escalation(brain_db, enable_brain):
    team_id = ObjectId()
    prompt = "Brand-new question with no knowledge match xyz123"

    with patch(
        "app.services.brain.router.try_brain_answer",
        new_callable=AsyncMock,
        return_value=None,
    ), patch(
        "app.services.brain.rag.build_rag_context",
        new_callable=AsyncMock,
        return_value=("", []),
    ), patch(
        "app.services.ai_cascade.cascade_generate_text",
        new_callable=AsyncMock,
        return_value=("Fresh AI answer", {"mode": "free-only", "finalProvider": "gemini"}),
    ):
        await brain_wrap_cascade(
            brain_db,
            prompt,
            feature="caption",
            team_id=team_id,
        )

    knowledge = [
        d
        for d in brain_db.brain_knowledge.docs.values()
        if d.get("kind") == "qa" and d.get("question") == prompt
    ]
    assert len(knowledge) == 1
    assert knowledge[0]["question"] == prompt
    assert knowledge[0]["answer"] == "Fresh AI answer"
    assert knowledge[0]["quality"] == "pending"

    interactions = list(brain_db.brain_interactions.docs.values())
    assert len(interactions) == 1
    assert interactions[0]["route"] in ("web_free", "premium", "free")


@pytest.mark.asyncio
async def test_web_findings_cached(brain_db, enable_brain, monkeypatch):
    from app.services.brain.embeddings import embed_text
    from app.models.common import utc_now

    team_id = ObjectId()
    query = "latest GST rate for small business India"
    snippet = "WEB RESEARCH (cached for Novaro Brain):\n- GST: 18%"
    query_vec = await embed_text(query)

    await brain_db.brain_web_cache.insert_one(
        {
            "teamId": team_id,
            "query": query,
            "snippet": snippet,
            "sources": [{"type": "web", "title": "GST", "url": "https://example.com"}],
            "embedding": query_vec,
            "fetchedAt": utc_now(),
        }
    )

    cached = await get_cached_web_context(brain_db, team_id=team_id, query=query)
    assert cached == snippet

    monkeypatch.setattr(settings, "google_search_api_key", "")
    monkeypatch.setattr(settings, "google_cse_id", "")
    result = await search_web_and_cache(brain_db, team_id=team_id, query=query)
    assert snippet in result
    assert await brain_db.brain_web_cache.count_documents({}) == 1
