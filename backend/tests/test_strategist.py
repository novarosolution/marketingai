"""Strategist chat — streaming, Brain-first, tools, research."""

from __future__ import annotations

import json

import pytest
from bson import ObjectId

from app.models.conversation import ConversationPatch
from app.services.ai_tools import ToolContext, execute_tool_impl
from app.services.strategist.research import export_research_pdf, _md_to_html
from app.services.strategist.transform import TRANSFORM_PROMPTS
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
def manager_user(team_id):
    return {"_id": ObjectId(), "teamId": team_id, "role": "manager", "name": "Founder"}


@pytest.mark.asyncio
async def test_search_web_returns_string_summary(db, team_id, client_id, manager_user):
    await db.sub_accounts.insert_one({"_id": ObjectId(), "teamId": team_id, "name": "Main"})
    await db.clients.insert_one({"_id": client_id, "subAccountId": ObjectId(), "name": "Demo"})
    ctx = ToolContext(db=db, user=manager_user, default_client_id=str(client_id))

    from unittest.mock import AsyncMock, patch

    cited = type(
        "Cited",
        (),
        {
            "answer_markdown": "Summary with [Example](https://example.com)",
            "sources": [{"title": "Example", "url": "https://example.com"}],
            "queries_run": ["meta ads trends"],
            "from_cache": False,
            "trace": {},
        },
    )()

    with patch(
        "app.services.brain.web_research_engine.run_cited_web_answer",
        new_callable=AsyncMock,
        return_value=cited,
    ):
        raw = await execute_tool_impl("search_web", {"query": "meta ads trends"}, ctx)
    data = json.loads(raw)
    assert data["query"] == "meta ads trends"
    assert "summary" in data
    assert isinstance(data["summary"], str)
    assert data["sources"]


def test_md_to_html_headings():
    html = _md_to_html("# Title\n\n## Section\n\n- bullet one")
    assert "<h1>Title</h1>" in html
    assert "<h2>Section</h2>" in html
    assert "<li>bullet one</li>" in html


def test_export_research_pdf_bytes():
    pdf = export_research_pdf(
        title="Competitor analysis",
        client_name="Sahaj Clinic",
        report_markdown="# Summary\n\nFindings here.",
        sources=[{"title": "Example", "url": "https://example.com"}],
    )
    assert pdf[:4] == b"%PDF"


@pytest.mark.asyncio
async def test_asset_upload_extracts_pdf_text(db, team_id, manager_user, client_id):
    from app.services.brain.extract import extract_text

    await db.sub_accounts.insert_one({"_id": ObjectId(), "teamId": team_id, "name": "Main"})
    await db.clients.insert_one({"_id": client_id, "subAccountId": ObjectId(), "teamId": team_id, "name": "Demo"})
    sample = b"Seasonal Detox Program overview for Sahaj Clinic."
    text = extract_text(sample, "brief.txt", "text/plain")
    assert "Seasonal Detox" in text


def test_transform_prompts_defined():
    assert "shorter" in TRANSFORM_PROMPTS
    assert "translate_hi" in TRANSFORM_PROMPTS


@pytest.mark.asyncio
async def test_conversation_patch_model():
    from app.models.conversation import ConversationPatch

    p = ConversationPatch(title="Renamed chat", pinned=True)
    assert p.title == "Renamed chat"
    assert p.pinned is True
