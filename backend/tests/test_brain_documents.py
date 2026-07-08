"""Brain document ingestion — chunk, retrieve, cite."""

from __future__ import annotations

import pytest
from bson import ObjectId

from app.services.brain.ingestion import (
    chunk_text,
    content_hash,
    ingest_pasted_text,
)
from app.services.brain.rag import build_rag_context
from app.services.brain.router import try_brain_answer
from app.services.brain.search import search_brain
from tests.fake_mongo import FakeDB


@pytest.fixture
def db():
    return FakeDB()


@pytest.fixture
def team_id():
    return ObjectId()


@pytest.fixture
def enable_brain(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "brain_enabled", True)
    monkeypatch.setattr(settings, "brain_confidence_threshold", 0.35)


def test_chunk_text_splits_long_content():
    text = "Paragraph one.\n\n" + ("Word " * 400)
    chunks = chunk_text(text, chunk_size=200, overlap=30)
    assert len(chunks) >= 2
    assert all(len(c) >= 40 for c in chunks)


def test_content_hash_dedupe_key():
    a = content_hash(b"hello")
    b = content_hash(b"hello")
    c = content_hash(b"world")
    assert a == b
    assert a != c


@pytest.mark.asyncio
async def test_ingested_doc_retrievable_and_cited(db, team_id, enable_brain):
    unique = "NOVARO-DOC-TOKEN-7742"
    body = (
        f"Agency retainer policy ({unique}): All SMB clients on Growth plan receive "
        "4 Reels + 2 static posts weekly. WhatsApp broadcast requires DPDP opt-in."
    )
    result = await ingest_pasted_text(
        db,
        team_id=team_id,
        text=body,
        title="Agency Retainer Policy",
        scope="global",
        document_date="2026-03-01",
    )
    assert result["chunkCount"] >= 1
    assert not result.get("deduplicated")

    matches = await search_brain(
        db,
        team_id=team_id,
        query=f"What is the retainer policy {unique}?",
        limit=3,
        min_score=0.0,
    )
    assert matches
    assert unique in matches[0].answer
    assert matches[0].sources
    assert matches[0].sources[0].get("title") == "Agency Retainer Policy.txt"

    rag_text, rag_sources = await build_rag_context(
        db,
        team_id=team_id,
        query=f"retainer policy {unique}",
    )
    assert unique in rag_text
    assert rag_sources[0]["title"]

    hit = await try_brain_answer(
        db,
        team_id=team_id,
        prompt=f"Summarize the agency retainer policy {unique}",
        feature="social",
    )
    assert hit is not None
    text, trace = hit
    assert unique in text
    assert trace.get("brainSources")
    assert any(
        unique in (s.get("title") or "") or "Retainer" in (s.get("title") or "")
        for s in trace["brainSources"]
    )


@pytest.mark.asyncio
async def test_duplicate_upload_deduplicated(db, team_id):
    text = "Dedupe test: Novaro always cites source documents in Brain answers."
    r1 = await ingest_pasted_text(db, team_id=team_id, text=text, title="Dedupe doc")
    r2 = await ingest_pasted_text(db, team_id=team_id, text=text, title="Dedupe doc")
    assert r1["documentId"]
    assert r2["deduplicated"] is True
    assert r2["documentId"] == r1["documentId"]
