"""Reasoning pipeline — routing, planning, self-check."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from bson import ObjectId

from app.services.reasoning.classify import classify_question
from app.services.reasoning.clean import clean_final_answer
from app.services.reasoning.pipeline import (
    ReasoningResult,
    _append_verification_note,
    run_chat_with_reasoning,
    run_complex_chat,
    stream_chat_with_reasoning,
)
from app.services.reasoning.verify import heuristic_unsupported_claims


@pytest.fixture
def db():
    from tests.fake_mongo import FakeDB

    return FakeDB()


@pytest.fixture
def team_id():
    return ObjectId()


@pytest.fixture
def user_id():
    return ObjectId()


def test_classify_simple_questions():
    assert classify_question("What's our CTR this week?") == "simple"
    assert classify_question("How many leads did we get?") == "simple"
    assert classify_question("Define ROAS") == "simple"


def test_classify_complex_questions():
    q = (
        "Compare our Meta vs Google performance for Sahaj Clinic, "
        "analyze why leads dropped, and propose a step-by-step action plan for next week."
    )
    assert classify_question(q) == "complex"
    assert classify_question("What should we prioritize across all clients this month?") == "complex"
    assert classify_question("First improve CTR and also reduce CPL — how?") == "complex"


def test_verification_note_appended():
    note = _append_verification_note("Revenue grew 40%.", ["40% revenue growth"])
    assert "Verification" in note
    assert "40% revenue growth" in note


def test_clean_final_answer_strips_scratch():
    raw = "Step 1: gather metrics\n\n**CTR:** 2.4% this week."
    assert "Step 1" not in clean_final_answer(raw)
    assert "2.4%" in clean_final_answer(raw)


def test_heuristic_flags_unsupported_numbers():
    evidence = "CTR improved 2%."
    answer = "Revenue grew 40% and we acquired 500 new patients."
    flags = heuristic_unsupported_claims(answer, evidence)
    assert any("40" in f for f in flags)
    assert any("500" in f for f in flags)


@pytest.mark.asyncio
async def test_complex_path_plans_and_answers(db, team_id, user_id):
    plan = {
        "steps": [
            {"step": 1, "action": "Compare Meta vs Google CPL", "source": "metrics"},
            {"step": 2, "action": "Identify lead drop causes", "source": "brain"},
            {"step": 3, "action": "Draft weekly action plan", "source": "general"},
        ],
        "keyPointsToAddress": ["CPL comparison", "lead drop", "next steps"],
        "dataGaps": ["Offline conversion data"],
    }
    answer = (
        "**Meta vs Google:** Meta CPL is lower this month.\n"
        "**Lead drop:** Form friction likely reduced submissions.\n"
        "**Next week:** Simplify landing page and test two ad hooks."
    )

    with patch(
        "app.services.reasoning.pipeline.assemble_legacy_style",
        new_callable=AsyncMock,
        return_value=(
            "MEMORY:\nClient prefers Hindi creatives.\n\nBRAIN:\nPrior campaign notes on Sahaj.",
            [{"type": "brain", "title": "Note"}],
            ["memory_retrieval", "search_brain"],
        ),
    ), patch(
        "app.services.reasoning.pipeline.cascade_generate_json",
        new_callable=AsyncMock,
        side_effect=[
            (plan, {"finalProvider": "groq"}),
            (
                {
                    "supportedClaims": ["Meta CPL is lower"],
                    "unsupportedClaims": [],
                    "needsRevision": False,
                    "revisedAnswer": "",
                },
                {"finalProvider": "groq"},
            ),
        ],
    ), patch(
        "app.services.reasoning.pipeline.cascade_generate_text",
        new_callable=AsyncMock,
        return_value=(answer, {"mode": "free-only", "finalProvider": "groq", "finalModel": "llama"}),
    ):
        result = await run_complex_chat(
            db,
            message="Compare Meta vs Google and plan next week for Sahaj.",
            system="You are Novaro Strategist.",
            team_id=team_id,
            client_id=None,
            user_id=user_id,
        )

    assert isinstance(result, ReasoningResult)
    assert result.reasoning_path == "complex"
    assert len(result.trace["reasoningPlan"]["steps"]) == 3
    assert "Meta vs Google" in result.reply
    assert "Lead drop" in result.reply
    assert result.trace["selfCheckFlags"] == []


@pytest.mark.asyncio
async def test_self_check_flags_unsupported_claims(db, team_id, user_id):
    answer = "Revenue grew 40% and we acquired 500 new patients last week."
    revised = "Revenue trend is unclear from available data; patient volume not in evidence."

    with patch(
        "app.services.reasoning.pipeline.assemble_legacy_style",
        new_callable=AsyncMock,
        return_value=(
            "BRAIN:\nCTR improved 2%.",
            [{"type": "brain", "title": "Metrics"}],
            ["search_brain"],
        ),
    ), patch(
        "app.services.reasoning.pipeline.cascade_generate_json",
        new_callable=AsyncMock,
        side_effect=[
            (
                {"steps": [{"step": 1, "action": "Summarize", "source": "brain"}], "keyPointsToAddress": [], "dataGaps": []},
                {},
            ),
            (
                {
                    "supportedClaims": ["CTR improved 2%"],
                    "unsupportedClaims": ["40% revenue growth", "500 new patients"],
                    "needsRevision": True,
                    "revisedAnswer": revised,
                },
                {},
            ),
        ],
    ), patch(
        "app.services.reasoning.pipeline.cascade_generate_text",
        new_callable=AsyncMock,
        return_value=(answer, {"finalProvider": "groq"}),
    ):
        result = await run_complex_chat(
            db,
            message="Analyze performance and compare channels step by step.",
            system="System",
            team_id=team_id,
            client_id=None,
            user_id=user_id,
        )

    assert "500 new patients" in result.self_check_flags[1] or any(
        "500" in f for f in result.self_check_flags
    )
    assert revised in result.reply
    assert result.trace["selfCheck"]["unsupported"]


@pytest.mark.asyncio
async def test_router_simple_vs_complex(db, team_id, user_id):
    with patch(
        "app.services.reasoning.pipeline.run_simple_chat",
        new_callable=AsyncMock,
        return_value=ReasoningResult(reply="Quick hit", trace={"reasoningPath": "simple"}, reasoning_path="simple"),
    ) as simple:
        r = await run_chat_with_reasoning(
            db,
            message="What's our CTR?",
            system="Sys",
            team_id=team_id,
            client_id=None,
            user_id=user_id,
        )
        simple.assert_awaited_once()
        assert r.reasoning_path == "simple"

    with patch(
        "app.services.reasoning.pipeline.run_complex_chat",
        new_callable=AsyncMock,
        return_value=ReasoningResult(reply="Deep answer", trace={"reasoningPath": "complex"}, reasoning_path="complex"),
    ) as complex_fn:
        await run_chat_with_reasoning(
            db,
            message="Compare all channels and build a step-by-step plan.",
            system="Sys",
            team_id=team_id,
            client_id=None,
            user_id=user_id,
        )
        complex_fn.assert_awaited_once()


@pytest.mark.asyncio
async def test_stream_emits_status_and_text(db, team_id, user_id):
    with patch(
        "app.services.reasoning.pipeline.run_simple_chat",
        new_callable=AsyncMock,
        return_value=ReasoningResult(reply="Hello world stream", trace={}, reasoning_path="simple"),
    ):
        events = [
            e
            async for e in stream_chat_with_reasoning(
                db,
                message="What's our CTR?",
                system="Sys",
                team_id=team_id,
                client_id=None,
                user_id=user_id,
            )
        ]

    assert events[0] == {"status": "Quick answer…"}
    assert any("text" in e for e in events)
    assert events[-1]["result"].reply == "Hello world stream"
