"""Self-knowledge — honest meta-answers from registry, Brain, and memory."""

from __future__ import annotations

import pytest
from bson import ObjectId

from app.services.ai_tool_registry import TOOL_SPECS
from app.services.ai_tool_runner import invoke_tool
from app.services.ai_tools import ToolContext
from app.services.self_knowledge.answers import (
    build_self_knowledge_answer,
    classify_self_query,
    is_self_knowledge_query,
)
from app.services.self_knowledge.registry import build_capabilities_registry, has_capability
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


@pytest.fixture
def founder_user(team_id, user_id):
    return {
        "_id": user_id,
        "teamId": team_id,
        "role": "founder",
        "name": "Kuldip",
        "email": "founder@test.com",
    }


def test_registry_auto_generated_from_tools(founder_user):
    reg = build_capabilities_registry(founder_user)
    assert reg["toolCounts"]["total"] == len(TOOL_SPECS)
    assert reg["featureCount"] > 20
    assert "get_my_capabilities" in reg["readTools"]
    assert "limitations" in reg and len(reg["limitations"]) >= 3


def test_meta_question_detection():
    assert is_self_knowledge_query("What can you do?")
    assert is_self_knowledge_query("What have you learned this week?")
    assert is_self_knowledge_query("What do you know about Sahaj Clinic?")
    assert classify_self_query("What can you do?") == "capabilities"
    assert classify_self_query("What have you learned?") == "learned"
    assert not is_self_knowledge_query("Draft a re-engagement email for Rajesh")


def test_unknown_capability_declined_honestly(founder_user):
    check = has_capability("make phone calls automatically", founder_user)
    assert check["hasCapability"] is False
    assert "does not support" in check["reason"].lower() or check["reason"]


@pytest.mark.asyncio
async def test_capabilities_answer_uses_registry(db, founder_user):
    result = await build_self_knowledge_answer(
        db, user=founder_user, message="What can you do?"
    )
    assert result["queryKind"] == "capabilities"
    assert "get_my_capabilities" in result["toolsUsed"]
    assert str(len(TOOL_SPECS)) in result["reply"] or "Tools wired" in result["reply"]
    assert "foundation model" in result["reply"].lower()
    assert result["sources"]["registry"]["toolCount"] == len(TOOL_SPECS)


@pytest.mark.asyncio
async def test_learned_answer_uses_brain_stats(db, team_id, founder_user):
    await db.brain_knowledge.insert_one(
        {
            "teamId": team_id,
            "question": "How to improve Meta ROAS?",
            "answer": "Test",
            "status": "active",
            "kind": "qa",
            "taskType": "ads",
        }
    )
    await db.brain_interactions.insert_one(
        {"teamId": team_id, "route": "brain", "externalCall": False, "userAction": "none"}
    )
    result = await build_self_knowledge_answer(
        db, user=founder_user, message="What have you learned?"
    )
    assert result["queryKind"] == "learned"
    assert "get_brain_status" in result["toolsUsed"]
    assert "knowledge" in result["reply"].lower()


@pytest.mark.asyncio
async def test_client_knowledge_answer(db, team_id, user_id, client_id, founder_user):
    sub_id = ObjectId()
    await db.sub_accounts.insert_one({"_id": sub_id, "teamId": team_id, "name": "Main"})
    await db.clients.insert_one(
        {"_id": client_id, "subAccountId": sub_id, "name": "Sahaj Clinic", "status": "active", "industry": "Healthcare"}
    )
    await db.brand_kits.insert_one({"clientId": client_id, "voice": "Warm clinical tone"})
    await db.ai_memories.insert_one(
        {
            "teamId": team_id,
            "clientId": client_id,
            "scope": "client",
            "status": "active",
            "content": "Prefers WhatsApp over email for follow-ups",
            "importance": 0.8,
            "source": "chat",
        }
    )
    result = await build_self_knowledge_answer(
        db,
        user=founder_user,
        message="What do you know about Sahaj Clinic?",
        client_id=str(client_id),
    )
    assert result["queryKind"] == "client_knowledge"
    assert "Sahaj Clinic" in result["reply"]
    assert "WhatsApp" in result["reply"] or "memory" in result["reply"].lower()


@pytest.mark.asyncio
async def test_unsure_answer_uses_acceptance_gaps(db, team_id, founder_user):
    result = await build_self_knowledge_answer(
        db, user=founder_user, message="What are you unsure about?"
    )
    assert result["queryKind"] == "strengths_weaknesses"
    assert "get_brain_status" in result["toolsUsed"]
    assert "confident" in result["reply"].lower() or "unsure" in result["reply"].lower()


@pytest.mark.asyncio
async def test_training_answer(db, founder_user):
    result = await build_self_knowledge_answer(
        db, user=founder_user, message="How do I make you smarter?"
    )
    assert result["queryKind"] == "training"
    assert "get_training_guidance" in result["toolsUsed"]
    assert "feedback" in result["reply"].lower() or "brain" in result["reply"].lower()
    assert "fine-tune" in result["reply"].lower() or "retrain" in result["reply"].lower()


@pytest.mark.asyncio
async def test_capability_check_phone_calls(db, founder_user):
    result = await build_self_knowledge_answer(
        db, user=founder_user, message="Can you make phone calls automatically?"
    )
    assert result["queryKind"] == "capability_check"
    assert "check_capability" in result["toolsUsed"]
    assert "no" in result["reply"].lower()
    assert "phone" in result["reply"].lower()


@pytest.mark.asyncio
async def test_introspection_tool_invoke(db, team_id, founder_user, client_id):
    sub_id = ObjectId()
    await db.sub_accounts.insert_one({"_id": sub_id, "teamId": team_id, "name": "Main"})
    await db.clients.insert_one(
        {"_id": client_id, "subAccountId": sub_id, "name": "Demo", "status": "active"}
    )
    ctx = ToolContext(db=db, user=founder_user, default_client_id=str(client_id))
    raw = await invoke_tool("get_my_capabilities", {}, ctx)
    import json

    data = json.loads(raw)
    assert data["toolCounts"]["total"] == len(TOOL_SPECS)

    raw2 = await invoke_tool("check_capability", {"query": "phone call"}, ctx)
    check = json.loads(raw2)
    assert check["hasCapability"] is False
