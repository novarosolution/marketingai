"""Web research engine tests."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from bson import ObjectId

from app.models.common import utc_now
from app.services.brain.web_freshness import (
    freshness_ttl_days,
    is_entry_stale,
    is_time_sensitive,
)
from app.services.brain.web_research_engine import (
    WebSource,
    expand_queries,
    run_cited_web_answer,
    run_deep_research_report,
    _format_sources_footer,
)
from tests.fake_mongo import FakeDB


def test_time_sensitive_detection():
    assert is_time_sensitive("latest Instagram trends 2025")
    assert not is_time_sensitive("what is a good email subject line guide")


def test_freshness_ttl():
    assert freshness_ttl_days("latest news today") == 2
    assert freshness_ttl_days("how to write ad copy") == 7


def test_is_entry_stale():
    past = utc_now() - timedelta(days=1)
    assert is_entry_stale({"freshUntil": past})
    future = utc_now() + timedelta(days=5)
    assert not is_entry_stale({"freshUntil": future})


def test_expand_queries_deep():
    qs = expand_queries("AI marketing", deep=True, client_name="Acme")
    assert len(qs) >= 4
    assert "Acme" in qs[0]


def test_sources_footer_has_links():
    sources = [WebSource(title="Example", url="https://example.com", snippet="hi")]
    footer = _format_sources_footer(sources)
    assert "[Example](https://example.com)" in footer


@pytest.fixture
def db():
    return FakeDB()


@pytest.mark.asyncio
async def test_cited_answer_uses_mock_search(db):
    team_id = ObjectId()
    user_id = ObjectId()

    mock_sources = [
        WebSource(title="Trend Report", url="https://example.com/trends", snippet="Growth up 12%")
    ]

    with patch(
        "app.services.brain.web_research_engine.multi_search",
        new_callable=AsyncMock,
        return_value=mock_sources,
    ), patch(
        "app.services.brain.web_research_engine.synthesize_cited_answer",
        new_callable=AsyncMock,
        return_value=(
            "Trends show growth [Trend Report](https://example.com/trends)",
            {"finalProvider": "groq", "webResearchUsed": True},
        ),
    ), patch(
        "app.services.brain.web_research_engine.store_research_in_brain",
        new_callable=AsyncMock,
        return_value="kid123",
    ), patch(
        "app.services.brain.web_research_engine.get_fresh_brain_research",
        new_callable=AsyncMock,
        return_value=None,
    ):
        result = await run_cited_web_answer(
            db,
            team_id=team_id,
            user_id=user_id,
            query="latest social trends 2025",
            force_refresh=True,
        )

    assert "example.com" in result.answer_markdown
    assert result.sources
    assert result.trace.get("brainStored") is True


@pytest.mark.asyncio
async def test_deep_report_structure(db):
    team_id = ObjectId()
    user_id = ObjectId()

    with patch(
        "app.services.brain.web_research_engine.multi_search",
        new_callable=AsyncMock,
        return_value=[WebSource(title="Src", url="https://a.com", excerpt="Data")],
    ), patch(
        "app.services.brain.web_research_engine.synthesize_deep_report",
        new_callable=AsyncMock,
        return_value=(
            "# Executive summary\n\nFindings [Src](https://a.com)",
            {"mode": "deep-research", "finalProvider": "claude"},
        ),
    ), patch(
        "app.services.brain.web_research_engine.store_research_in_brain",
        new_callable=AsyncMock,
        return_value="kid456",
    ), patch(
        "app.services.brain.rag.build_rag_context",
        new_callable=AsyncMock,
        return_value=("", []),
    ):
        result = await run_deep_research_report(
                db,
                team_id=team_id,
                user_id=user_id,
                topic="Competitor landscape",
                force_refresh=True,
            )

    assert "Executive summary" in result.report_markdown
    assert result.sources
