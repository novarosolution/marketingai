"""Long-term memory — capture, retrieval, scoping, and privacy."""

from __future__ import annotations

import pytest
from bson import ObjectId

from app.models.memory import MemoryCreate
from app.services.memory.capture import parse_remember_intent, save_explicit_memory
from app.services.memory.context import build_memory_context
from app.services.memory.search import list_memories, retrieve_memories
from app.services.memory.store import COLLECTION, create_memory, delete_memory, reset_client_memories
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
def client_a():
    return ObjectId()


@pytest.fixture
def client_b():
    return ObjectId()


@pytest.fixture
def member_user(team_id, user_id):
    return {"_id": user_id, "teamId": team_id, "role": "member", "name": "Priya"}


@pytest.mark.asyncio
async def test_parse_remember_intent():
    assert parse_remember_intent("Remember that Priya prefers short punchy captions") == "Priya prefers short punchy captions"
    assert parse_remember_intent("hello") is None


@pytest.mark.asyncio
async def test_create_and_retrieve_client_memory(db, team_id, user_id, client_a, member_user):
    mid = await create_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content="Sahaj Clinic audience is 25-45 women in Ahmedabad",
        scope="client",
        client_id=str(client_a),
        source="explicit",
        importance=0.9,
    )
    assert mid

    matches = await retrieve_memories(
        db,
        team_id=team_id,
        user_id=user_id,
        query="Who is Sahaj Clinic's target audience?",
        client_id=str(client_a),
        limit=5,
        min_score=0.1,
    )
    assert any("Ahmedabad" in m.content for m in matches)


@pytest.mark.asyncio
async def test_client_memory_never_crosses_clients(db, team_id, user_id, client_a, client_b, member_user):
    await create_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content="Client A rejected aggressive ad copy",
        scope="client",
        client_id=str(client_a),
        source="explicit",
    )
    await create_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content="Client B loves bold promotional tone",
        scope="client",
        client_id=str(client_b),
        source="explicit",
    )

    for_client_b = await retrieve_memories(
        db,
        team_id=team_id,
        user_id=user_id,
        query="ad copy tone preferences",
        client_id=str(client_b),
        limit=10,
        min_score=0.05,
    )
    contents = " ".join(m.content for m in for_client_b)
    assert "Client B" in contents or "bold promotional" in contents
    assert "Client A rejected" not in contents


@pytest.mark.asyncio
async def test_dedupe_on_duplicate_content(db, team_id, user_id, client_a):
    content = "Always use WhatsApp CTA on Sahaj posts"
    id1 = await create_memory(
        db, team_id=team_id, user_id=user_id, content=content, scope="client", client_id=str(client_a)
    )
    id2 = await create_memory(
        db, team_id=team_id, user_id=user_id, content=content, scope="client", client_id=str(client_a)
    )
    assert id1 == id2


@pytest.mark.asyncio
async def test_build_memory_context_block(db, team_id, user_id, client_a):
    await create_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content="Priya prefers short punchy captions",
        scope="user",
        source="explicit",
        importance=0.85,
        pinned=True,
    )
    block, recall = await build_memory_context(
        db,
        team_id=team_id,
        user_id=user_id,
        query="Write an Instagram caption",
        client_id=str(client_a),
    )
    assert "LONG-TERM MEMORY" in block
    assert any("Priya" in r.content for r in recall)


@pytest.mark.asyncio
async def test_delete_and_reset_client_memories(db, team_id, user_id, client_a):
    mid = await create_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content="Temporary client note",
        scope="client",
        client_id=str(client_a),
    )
    assert mid
    assert await delete_memory(db, team_id=team_id, memory_id=mid)

    await create_memory(
        db, team_id=team_id, user_id=user_id, content="Another note", scope="client", client_id=str(client_a)
    )
    count = await reset_client_memories(db, team_id=team_id, client_id=str(client_a))
    assert count >= 1


@pytest.mark.asyncio
async def test_explicit_save_memory(db, team_id, user_id, client_a, member_user):
    mid = await save_explicit_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content="Use formal Hindi for Sahaj Clinic WhatsApp",
        client_id=str(client_a),
    )
    assert mid
    doc = await db.ai_memories.find_one({"_id": ObjectId(mid)})
    assert doc["source"] == "explicit"
    assert doc["scope"] == "client"


@pytest.mark.asyncio
async def test_memory_recalled_across_separate_chats(db, team_id, user_id, client_a):
    """Fact saved in chat 1 must appear in chat 2 context (different conversation)."""
    from app.services.context_retrieval.assembler import assemble_chat_context

    fact = "Always end Sahaj Clinic captions with a WhatsApp CTA button"
    await create_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content=fact,
        scope="client",
        client_id=str(client_a),
        source="chat",
        importance=0.9,
        pinned=True,
    )

    chat1 = await assemble_chat_context(
        db,
        query="Draft a Reels caption for Sahaj Clinic",
        team_id=team_id,
        user_id=user_id,
        client_id=str(client_a),
    )
    assert not chat1.memories_used or any("WhatsApp" in m.content for m in chat1.memories_used)

    chat2 = await assemble_chat_context(
        db,
        query="Write another Instagram post for the wellness client",
        team_id=team_id,
        user_id=user_id,
        client_id=str(client_a),
    )
    assert any("WhatsApp" in m.content for m in chat2.memories_used)
    assert "LONG-TERM MEMORY" in chat2.context_block or "WhatsApp" in chat2.context_block


@pytest.mark.asyncio
async def test_dpdp_erasure_purges_client_memories(db, team_id, user_id, client_a):
    from app.services.client_dpdp import erase_client_data

    await create_memory(
        db,
        team_id=team_id,
        user_id=user_id,
        content="Client-specific pricing note",
        scope="client",
        client_id=str(client_a),
    )
    assert await db.ai_memories.count_documents({"clientId": client_a}) >= 1

    await db.clients.insert_one({"_id": client_a, "name": "Test Client", "teamId": team_id})
    result = await erase_client_data(db, str(client_a), reason="test")
    assert result["deleted"].get("ai_memories", 0) >= 1
    assert await db.ai_memories.count_documents({"clientId": client_a, "scope": "client"}) == 0


@pytest.mark.asyncio
async def test_list_memories_user_isolation(db, team_id, user_id, client_a):
    other_user = ObjectId()
    await create_memory(
        db, team_id=team_id, user_id=user_id, content="My private preference", scope="user"
    )
    await create_memory(
        db, team_id=team_id, user_id=other_user, content="Other user preference", scope="user"
    )

    items, total = await list_memories(db, team_id=team_id, user_id=user_id)
    contents = " ".join(i["content"] for i in items)
    assert "My private preference" in contents
    assert "Other user preference" not in contents
