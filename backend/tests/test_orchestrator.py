"""Tests for unified AI orchestrator."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from bson import ObjectId

from app.config import settings
from app.services.brain.knowledge import store_knowledge
from app.services.orchestrator.classify import classify_intent
from app.services.orchestrator.pipeline import run_orchestrator
from app.services.orchestrator.trace import build_path_summary, step
from tests.fake_mongo import FakeDB


@pytest.fixture
def db():
    return FakeDB()


@pytest.fixture
def enable_brain(monkeypatch):
    monkeypatch.setattr(settings, "brain_enabled", True)
    monkeypatch.setattr(settings, "brain_confidence_threshold", 0.5)


@pytest.fixture
def user_team():
    team_id = ObjectId()
    user_id = ObjectId()
    user = {"_id": user_id, "teamId": team_id, "role": "manager", "email": "t@test.com"}
    return team_id, user_id, user


def test_classify_intent_image():
    assert classify_intent("Generate an image for our summer sale banner") == "needs_image"


def test_classify_intent_data():
    assert classify_intent("Show me deals at risk for this client") == "needs_data"


def test_classify_intent_fresh():
    assert classify_intent("What are the latest Instagram trends in 2025?") == "needs_fresh_info"


def test_path_summary_recall():
    steps = [
        step("recall", status="hit", detail="90%"),
        step("compose", finalProvider="novaro_brain"),
    ]
    assert "Recalled" in build_path_summary(steps)


from app.models.ai_guardrails import GuardrailReport


def _passing_guardrails() -> GuardrailReport:
    return GuardrailReport(
        passed=True,
        isEstimate=True,
        requiresReview=False,
        issues=[],
        checksRun=["fact_check"],
        summary="All guardrail checks passed (estimate).",
    )


@pytest.mark.asyncio
async def test_orchestrator_recall_path(db, enable_brain, user_team):
    team_id, user_id, user = user_team
    q = "What is our refund policy for unused ad spend?"
    a = "Credits within 14 business days."

    await store_knowledge(
        db,
        team_id=team_id,
        question=q,
        answer=a,
        kind="qa",
        quality="accepted",
    )

    with patch(
        "app.services.orchestrator.pipeline.run_guardrails_on_output",
        new_callable=AsyncMock,
        return_value=_passing_guardrails(),
    ):
        result = await run_orchestrator(
            db,
            user=user,
            message=q,
            system="You are Novaro.",
            client_id=None,
        )

    assert a in result.reply
    assert result.trace.get("orchestrator") is True
    assert result.orchestrator_steps[0]["step"] == "recall"
    assert result.orchestrator_steps[0]["status"] == "hit"
    assert result.trace.get("externalCall") is False


@pytest.mark.asyncio
async def test_orchestrator_meta_path(db, enable_brain, user_team):
    _, _, user = user_team
    with patch(
        "app.services.orchestrator.pipeline.try_brain_answer",
        new_callable=AsyncMock,
        return_value=None,
    ):
        result = await run_orchestrator(
            db,
            user=user,
            message="What do you know?",
            system="You are Novaro.",
            client_id=None,
        )
    assert result.trace.get("intent") == "meta" or any(
        s.get("intent") == "meta" for s in result.orchestrator_steps
    )
    assert len(result.reply) > 20


@pytest.mark.asyncio
async def test_orchestrator_tool_path_uses_tools(db, enable_brain, user_team):
    team_id, user_id, user = user_team

    with patch(
        "app.services.orchestrator.pipeline.try_brain_answer",
        new_callable=AsyncMock,
        return_value=None,
    ), patch(
        "app.services.orchestrator.pipeline.agent_tools_available",
        return_value=True,
    ), patch(
        "app.services.orchestrator.pipeline.run_operations_agent",
        new_callable=AsyncMock,
    ) as mock_agent, patch(
        "app.services.orchestrator.pipeline.proposals_from_context",
        new_callable=AsyncMock,
        return_value=[],
    ), patch(
        "app.services.orchestrator.pipeline.run_guardrails_on_output",
        new_callable=AsyncMock,
        return_value=_passing_guardrails(),
    ), patch(
        "app.services.orchestrator.pipeline.learn_from_answer",
        new_callable=AsyncMock,
        side_effect=lambda db, **kwargs: kwargs["trace"],
    ):
        from app.services.ai_service import AgentResult

        mock_ctx = AsyncMock()
        mock_ctx.proposal_ids = []
        mock_agent.return_value = (
            AgentResult(reply="You have 3 deals at risk.", provider="claude", tools_used=["get_deals_at_risk"]),
            mock_ctx,
        )

        result = await run_orchestrator(
            db,
            user=user,
            message="Show me deals at risk",
            system="You are Novaro.",
            client_id=str(ObjectId()),
            history=[{"role": "user", "content": "Show me deals at risk"}],
        )

    assert "get_deals_at_risk" in result.tools_used
    assert any(s.get("step") == "gather" and s.get("tools") for s in result.orchestrator_steps)


@pytest.mark.asyncio
async def test_orchestrator_image_path_no_client(db, enable_brain, user_team):
    _, _, user = user_team
    with patch(
        "app.services.orchestrator.pipeline.try_brain_answer",
        new_callable=AsyncMock,
        return_value=None,
    ):
        result = await run_orchestrator(
            db,
            user=user,
            message="Generate an image for our product launch",
            system="You are Novaro.",
            client_id=None,
        )
    assert "client" in result.reply.lower()
    assert any(s.get("intent") == "needs_image" for s in result.orchestrator_steps)


@pytest.mark.asyncio
async def test_orchestrator_complex_uses_deep_reasoning_not_web_only(db, enable_brain, user_team):
    """Fresh + complex questions must plan+verify, not return web-cited answer only."""
    _, _, user = user_team
    complex_q = (
        "What are the latest Instagram ad trends in 2025 — compare them to our Sahaj Clinic "
        "Meta strategy, analyze why leads dropped, and propose a step-by-step action plan for next week."
    )

    from app.services.brain.web_research_engine import CitedResearchResult
    from app.services.reasoning.pipeline import ReasoningResult

    mock_cited = CitedResearchResult(
        answer_markdown="Web-only answer that should NOT be returned for complex.",
        sources=[{"title": "Blog", "url": "https://example.com"}],
        queries_run=["instagram trends 2025"],
        from_cache=False,
        trace={"finalProvider": "groq"},
    )

    with patch(
        "app.services.orchestrator.pipeline.try_brain_answer",
        new_callable=AsyncMock,
        return_value=None,
    ), patch(
        "app.services.brain.web_research_engine.run_cited_web_answer",
        new_callable=AsyncMock,
        return_value=mock_cited,
    ), patch(
        "app.services.orchestrator.pipeline.run_complex_chat",
        new_callable=AsyncMock,
        return_value=ReasoningResult(
            reply="**Trends:** Reels-first creative.\n**Plan:** Test two hooks.",
            trace={"reasoningPath": "complex", "finalProvider": "groq", "externalCall": True},
            self_check_flags=[],
            reasoning_path="complex",
        ),
    ) as mock_complex, patch(
        "app.services.orchestrator.pipeline.run_guardrails_on_output",
        new_callable=AsyncMock,
        return_value=_passing_guardrails(),
    ), patch(
        "app.services.orchestrator.pipeline.learn_from_answer",
        new_callable=AsyncMock,
        side_effect=lambda db, **kwargs: kwargs["trace"],
    ):
        result = await run_orchestrator(
            db,
            user=user,
            message=complex_q,
            system="You are Novaro.",
            client_id=None,
        )

    mock_complex.assert_awaited_once()
    assert "Web-only answer" not in result.reply
    assert result.trace.get("reasoningPath") == "complex"
