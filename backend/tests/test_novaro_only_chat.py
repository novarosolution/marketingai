"""Novaro-only personal chat — no external AI, teach, and research opt-in."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from bson import ObjectId

from app.config import settings
from app.services.brain.knowledge import store_knowledge
from app.services.novaro_only_chat import (
    NOVARO_ONLY_ANSWER_THRESHOLD,
    run_novaro_only_chat,
    store_research_to_brain,
    teach_novaro_brain,
    unknown_reply,
)
from tests.fake_mongo import FakeDB


@pytest.fixture
def db():
    return FakeDB()


@pytest.fixture
def enable_brain(monkeypatch):
    monkeypatch.setattr(settings, "brain_enabled", True)
    monkeypatch.setattr(settings, "brain_confidence_threshold", 0.5)
    monkeypatch.setattr(settings, "novaro_local_compose_enabled", False)


@pytest.fixture
def team_user():
    team_id = ObjectId()
    user_id = ObjectId()
    return team_id, user_id


@pytest.mark.asyncio
async def test_novaro_only_never_calls_external_provider(db, enable_brain, team_user):
    team_id, user_id = team_user
    question = "What is our agency refund policy for unused ad spend?"
    answer = "Unused ad spend is credited to the client wallet within 14 business days."

    await store_knowledge(
        db,
        team_id=team_id,
        question=question,
        answer=answer,
        kind="qa",
        task_type="personal_chat",
        quality="accepted",
    )

    with patch(
        "app.services.reasoning.pipeline.run_simple_chat",
        new_callable=AsyncMock,
    ) as mock_cascade, patch(
        "app.services.ai_cascade.cascade_generate_text",
        new_callable=AsyncMock,
    ) as mock_cascade_text:
        result = await run_novaro_only_chat(
            db,
            team_id=team_id,
            user_id=user_id,
            message=question,
            feature="personal_chat",
        )

    mock_cascade.assert_not_called()
    mock_cascade_text.assert_not_called()
    assert answer in result.reply
    assert result.trace.get("novaroOnly") is True
    assert result.trace.get("externalCall") is False
    assert result.trace.get("finalProvider") == "novaro_brain"
    assert result.unknown is False


@pytest.mark.asyncio
async def test_unknown_question_declined_honestly(db, enable_brain, team_user):
    team_id, user_id = team_user

    with patch(
        "app.services.novaro_only_chat.try_brain_answer",
        new_callable=AsyncMock,
        return_value=None,
    ), patch(
        "app.services.novaro_only_chat.search_brain",
        new_callable=AsyncMock,
        return_value=[],
    ), patch(
        "app.services.novaro_only_chat.retrieve_memories",
        new_callable=AsyncMock,
        return_value=[],
    ):
        result = await run_novaro_only_chat(
            db,
            team_id=team_id,
            user_id=user_id,
            message="What is the quantum flux capacitor setting for Novaro?",
            feature="personal_chat",
        )

    assert result.unknown is True
    assert "haven't learned" in result.reply.lower()
    assert result.trace.get("offers") == ["teach", "research"]
    assert result.trace.get("externalCall") is False
    assert "quantum flux" not in result.reply.lower() or "your question" in result.reply.lower()


@pytest.mark.asyncio
async def test_teach_saves_and_recalls(db, enable_brain, team_user):
    team_id, user_id = team_user
    question = "What is Novaro's preferred email send time for B2B?"
    taught = "Tuesday and Thursday at 10:00 AM IST for B2B audiences."

    entry_id = await teach_novaro_brain(
        db,
        team_id=team_id,
        user_id=user_id,
        question=question,
        answer=taught,
    )
    assert entry_id

    result = await run_novaro_only_chat(
        db,
        team_id=team_id,
        user_id=user_id,
        message=question,
        feature="personal_chat",
    )

    assert taught in result.reply or result.trace.get("brainConfidence", 0) >= NOVARO_ONLY_ANSWER_THRESHOLD * 0.9
    assert result.unknown is False
    assert result.trace.get("externalCall") is False


@pytest.mark.asyncio
async def test_research_opt_in_stores_to_brain(db, enable_brain, team_user):
    team_id, user_id = team_user
    question = "Summarize GDPR basics for email marketing"
    researched = "GDPR requires lawful basis, consent records, and easy unsubscribe."

    entry_id = await store_research_to_brain(
        db,
        team_id=team_id,
        user_id=user_id,
        question=question,
        answer=researched,
        source_provider="bedrock",
        source_model="nova-lite",
    )
    assert entry_id

    result = await run_novaro_only_chat(
        db,
        team_id=team_id,
        user_id=user_id,
        message=question,
        feature="personal_chat",
    )

    assert result.unknown is False
    assert researched in result.reply or "GDPR" in result.reply


@pytest.mark.asyncio
async def test_unknown_reply_offers_teach_and_research():
    text = unknown_reply("test question")
    assert "Teach me" in text
    assert "Research with full AI" in text
    assert "won't guess" in text.lower() or "won't guess" in text or "I only answer" in text
