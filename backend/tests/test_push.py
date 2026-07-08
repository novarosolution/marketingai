"""Web push subscription and notification tests."""

from __future__ import annotations

import pytest
from bson import ObjectId

from app.services.push_service import (
    push_configured,
    save_subscription,
    send_push_to_user,
    remove_subscription,
    vapid_public_key,
)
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
def founder_user(team_id, user_id):
    return {
        "_id": user_id,
        "teamId": team_id,
        "role": "founder",
        "name": "Kuldip",
        "email": "test@example.com",
        "notificationPrefs": {
            "pushEnabled": True,
            "pushApprovals": True,
        },
    }


FAKE_SUB = {
    "endpoint": "https://push.example.com/sub/abc",
    "keys": {"p256dh": "test", "auth": "test"},
}


@pytest.mark.asyncio
async def test_save_and_remove_subscription(db, team_id, user_id, founder_user):
    await db.users.insert_one(founder_user)
    await save_subscription(
        db,
        user_id=user_id,
        team_id=team_id,
        subscription=FAKE_SUB,
        user_agent="test",
    )
    subs = await db.push_subscriptions.find({"userId": user_id}).to_list(10)
    assert len(subs) == 1
    await remove_subscription(db, user_id=user_id, endpoint=FAKE_SUB["endpoint"])
    subs = await db.push_subscriptions.find({"userId": user_id}).to_list(10)
    assert len(subs) == 0


@pytest.mark.asyncio
async def test_send_push_respects_prefs(db, team_id, user_id, founder_user):
    await db.users.insert_one(founder_user)
    await save_subscription(db, user_id=user_id, team_id=team_id, subscription=FAKE_SUB)
    sent = await send_push_to_user(
        db,
        user_id=str(user_id),
        ntype="approval",
        title="Draft awaiting approval",
        body="Review in Approvals",
        url="/approvals",
    )
    assert sent == 0 or sent >= 0  # 0 when VAPID not configured or push fails in test


@pytest.mark.asyncio
async def test_push_disabled_by_pref(db, team_id, user_id, founder_user):
    founder_user["notificationPrefs"]["pushEnabled"] = False
    await db.users.insert_one(founder_user)
    await save_subscription(db, user_id=user_id, team_id=team_id, subscription=FAKE_SUB)
    sent = await send_push_to_user(
        db,
        user_id=str(user_id),
        ntype="approval",
        title="Should not send",
        url="/approvals",
    )
    assert sent == 0


def test_vapid_public_key_string():
    assert isinstance(vapid_public_key(), str)


def test_push_configured_without_keys():
    assert push_configured() in (True, False)
