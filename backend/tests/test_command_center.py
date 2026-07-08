"""Command center — briefing, attention queue, approval safety."""

from __future__ import annotations

from datetime import date

import pytest
from bson import ObjectId

from app.services.command_center.briefing import generate_agency_morning_briefing, get_user_layout
from app.services.command_center.service import build_attention_queue, get_command_center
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
def sub_id(team_id):
    return ObjectId()


@pytest.fixture
def founder_user(team_id, user_id):
    return {"_id": user_id, "teamId": team_id, "role": "founder", "name": "Kuldip", "email": "founder@test.com"}


@pytest.mark.asyncio
async def test_attention_queue_aggregates_proposals_and_tasks(db, team_id, user_id, client_id, sub_id, founder_user):
    await db.sub_accounts.insert_one({"_id": sub_id, "teamId": team_id, "name": "Main"})
    await db.clients.insert_one({"_id": client_id, "subAccountId": sub_id, "name": "Sahaj Clinic", "status": "active"})

    prop_id = ObjectId()
    await db.ai_proposals.insert_one(
        {
            "_id": prop_id,
            "clientId": client_id,
            "status": "pending",
            "action": {"label": "Draft re-engagement email", "kind": "save_email_draft", "risk": "draft"},
            "createdAt": date.today().isoformat(),
        }
    )
    await db.tasks.insert_one(
        {
            "_id": ObjectId(),
            "clientId": client_id,
            "title": "Follow up lead",
            "status": "open",
            "dueDate": date.today().isoformat(),
        }
    )

    from app.models.command_center import CommandCenterLayout

    layout = CommandCenterLayout()
    items = await build_attention_queue(
        db,
        client_ids=[client_id],
        names={str(client_id): "Sahaj Clinic"},
        layout=layout,
    )
    kinds = {i.kind for i in items}
    assert "proposal" in kinds
    assert "task" in kinds
    assert any(i.action_type == "approve" for i in items)


@pytest.mark.asyncio
async def test_briefing_generates_from_real_data(db, team_id, user_id, client_id, sub_id, founder_user):
    await db.sub_accounts.insert_one({"_id": sub_id, "teamId": team_id, "name": "Main"})
    await db.clients.insert_one({"_id": client_id, "subAccountId": sub_id, "name": "Demo Client", "status": "active"})
    await db.users.insert_one({**founder_user, "teamId": team_id})

    briefing = await generate_agency_morning_briefing(
        db, team_id=team_id, user=founder_user, force=True
    )
    assert briefing.greeting
    assert briefing.summary
    assert briefing.briefing_date == date.today().isoformat()


@pytest.mark.asyncio
async def test_get_command_center_response(db, team_id, user_id, client_id, sub_id, founder_user):
    await db.sub_accounts.insert_one({"_id": sub_id, "teamId": team_id, "name": "Main"})
    await db.clients.insert_one({"_id": client_id, "subAccountId": sub_id, "name": "Demo", "status": "active"})

    resp = await get_command_center(db, user=founder_user, refresh_briefing=True)
    assert resp.briefing.summary
    assert resp.client_count >= 1
    assert resp.role == "founder"


@pytest.mark.asyncio
async def test_layout_prefs_default(db, user_id):
    await db.users.insert_one({"_id": user_id, "commandCenterLayout": {}})
    layout = await get_user_layout(db, user_id)
    assert "briefing" in layout.card_order
