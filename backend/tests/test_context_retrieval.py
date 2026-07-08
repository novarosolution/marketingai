"""Context retrieval — re-rank, threshold, dedupe, budget."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from bson import ObjectId

from app.services.brain.ingestion import chunk_text, ingest_pasted_text
from app.services.brain.knowledge import store_knowledge
from app.services.brain.search import search_brain
from app.services.context_retrieval.assembler import assemble_chat_context
from app.services.context_retrieval.constants import BRAIN_RELEVANCE_THRESHOLD, MEMORY_RELEVANCE_THRESHOLD
from app.services.context_retrieval.rerank import dedupe_by_text, hybrid_relevance, lexical_overlap
from app.services.context_retrieval.rerank import RankedItem
from app.services.memory.store import create_memory
from tests.fake_mongo import FakeDB


@pytest.fixture
def db():
    return FakeDB()


@pytest.fixture
def team_id():
    return ObjectId()


@pytest.fixture
def user_id():
    return ObjectId()


@pytest.fixture
def client_id():
    return ObjectId()


def test_lexical_overlap_prefers_matching_terms():
    assert lexical_overlap("WhatsApp broadcast policy", "WhatsApp broadcast requires opt-in") > 0.3
    assert lexical_overlap("WhatsApp broadcast policy", "Instagram Reels posting schedule") < 0.2


def test_hybrid_relevance_beats_vector_only_on_keyword_match():
    vec_low = hybrid_relevance("retainer policy weekly posts", "Unrelated quantum physics", 0.55)
    vec_high = hybrid_relevance(
        "retainer policy weekly posts",
        "Retainer policy: 4 Reels and 2 static posts weekly for Growth plan clients.",
        0.42,
    )
    assert vec_high > vec_low


def test_dedupe_drops_near_duplicate_snippets():
    items = [
        RankedItem("1", "brain", "A", "WhatsApp broadcast requires DPDP opt-in for all patients.", 0.5, 0.5, {}),
        RankedItem("2", "brain", "B", "WhatsApp broadcast requires DPDP opt-in for patients in Gujarat.", 0.48, 0.48, {}),
        RankedItem("3", "memory", "C", "Client prefers Hindi ad creatives on Meta.", 0.6, 0.6, {}),
    ]
    out = dedupe_by_text(items)
    assert len(out) == 2
    assert out[0].item_id == "3"


def test_chunk_text_respects_paragraph_boundaries():
    text = "Intro paragraph about clinic.\n\nSecond paragraph about WhatsApp.\n\n" + ("Detail. " * 120)
    chunks = chunk_text(text, chunk_size=200, overlap=30)
    assert len(chunks) >= 2
    assert any("WhatsApp" in c for c in chunks)


@pytest.mark.asyncio
async def test_brain_search_excludes_irrelevant_with_threshold(db, team_id):
    token_relevant = "SAHAJ-WA-POLICY-8821"
    token_noise = "QUANTUM-MARKETING-9912"
    await store_knowledge(
        db,
        team_id=team_id,
        question=f"What is the WhatsApp policy {token_relevant}?",
        answer=f"All broadcasts need opt-in ({token_relevant}).",
        kind="marketing",
        quality="accepted",
    )
    await store_knowledge(
        db,
        team_id=team_id,
        question=f"Explain quantum chromodynamics {token_noise}",
        answer=f"Physics topic {token_noise} unrelated to clinic marketing.",
        kind="marketing",
        quality="accepted",
    )

    matches = await search_brain(
        db,
        team_id=team_id,
        query=f"WhatsApp broadcast rules for clinic {token_relevant}",
        limit=3,
        min_score=BRAIN_RELEVANCE_THRESHOLD,
        rerank=True,
    )
    assert matches
    assert token_relevant in matches[0].answer
    assert token_noise not in matches[0].answer


@pytest.mark.asyncio
async def test_assembler_returns_relevant_client_context(db, team_id, user_id, client_id):
    wa_token = "CLIENT-WA-RULE-5520"
    meta_token = "CLIENT-META-TIP-7731"
    await create_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content=f"For this client, always mention DPDP opt-in on WhatsApp ({wa_token}).",
        scope="client",
        client_id=str(client_id),
        importance=0.85,
    )
    await create_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content=f"Unrelated: competitor uses TikTok ads heavily ({meta_token}).",
        scope="client",
        client_id=str(client_id),
        importance=0.4,
    )
    await store_knowledge(
        db,
        team_id=team_id,
        question="WhatsApp compliance",
        answer=f"Use template messages and store consent ({wa_token}).",
        kind="marketing",
        quality="accepted",
        client_id=str(client_id),
    )

    assembled = await assemble_chat_context(
        db,
        query=f"What WhatsApp rules apply to this clinic? {wa_token}",
        team_id=team_id,
        user_id=user_id,
        client_id=str(client_id),
    )

    blob = assembled.context_block.lower()
    assert wa_token.lower() in blob
    assert meta_token.lower() not in blob
    assert assembled.retrieval_items
    assert all(item.relevance >= MEMORY_RELEVANCE_THRESHOLD or item.kind != "memory" for item in assembled.retrieval_items if item.kind == "memory" or item.relevance > 0)
    kinds = {item.kind for item in assembled.retrieval_items}
    assert "memory" in kinds or "brain" in kinds


@pytest.mark.asyncio
async def test_assembler_respects_char_budget(db, team_id, user_id):
    for i in range(12):
        await store_knowledge(
            db,
            team_id=team_id,
            question=f"Topic {i} padding " + ("word " * 40),
            answer=f"Answer block {i} " + ("detail " * 80),
            kind="marketing",
            quality="accepted",
        )

    assembled = await assemble_chat_context(
        db,
        query="Topic 3 padding detail",
        team_id=team_id,
        user_id=user_id,
        client_id=None,
    )
    assert len(assembled.context_block) <= 5600
    assert len(assembled.retrieval_items) <= 8


@pytest.mark.asyncio
async def test_ingested_doc_cited_in_assembly(db, team_id, user_id, enable_brain):
    unique = "NOVARO-RETRIEVAL-DEMO-4410"
    body = (
        f"Sahaj Clinic seasonal offer ({unique}): 20% off diabetes screening packages "
        "through March. Promote via WhatsApp and GBP posts only."
    )
    await ingest_pasted_text(
        db,
        team_id=team_id,
        text=body,
        title="Sahaj Seasonal Offer",
        scope="global",
    )

    assembled = await assemble_chat_context(
        db,
        query=f"What is the seasonal offer for Sahaj? {unique}",
        team_id=team_id,
        user_id=user_id,
        client_id=None,
    )
    assert unique in assembled.context_block
    titles = [item.title for item in assembled.retrieval_items]
    assert any("Sahaj" in t for t in titles)


@pytest.fixture
def enable_brain(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "brain_enabled", True)
    monkeypatch.setattr(settings, "brain_confidence_threshold", 0.35)
