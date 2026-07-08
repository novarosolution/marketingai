"""CRM deep-detail service tests: dedup, merge, import, DPDP, activity logging."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from bson import ObjectId

from app.services.contact_activity import log_message_activity
from app.services.contact_dedup import find_duplicate_groups, merge_contacts
from app.services.contact_dpdp import erase_contact_data, export_contact_data
from app.services.contact_import import import_contacts_with_mapping
from tests.fake_mongo import FakeDB


CLIENT_ID = ObjectId()
NOW = datetime.now(UTC)


async def _seed_contact(db: FakeDB, **overrides) -> dict:
    doc = {
        "clientId": CLIENT_ID,
        "name": "Test User",
        "email": "test@example.com",
        "phone": "9876543210",
        "whatsapp": "",
        "source": "web",
        "tags": [],
        "lifecycleStage": "lead",
        "score": 10,
        "ownerId": None,
        "lastActivityAt": NOW,
        "customFields": {},
        "createdAt": NOW,
        **overrides,
    }
    result = await db.contacts.insert_one(doc)
    doc["_id"] = result.inserted_id
    return doc


@pytest.mark.asyncio
async def test_find_duplicate_groups_by_email():
    db = FakeDB()
    await _seed_contact(db, name="A", email="dup@example.com", phone="111")
    await _seed_contact(db, name="B", email="dup@example.com", phone="222")

    groups = await find_duplicate_groups(db, client_id=str(CLIENT_ID))
    assert len(groups) == 1
    assert len(groups[0]["contacts"]) == 2


@pytest.mark.asyncio
async def test_merge_contacts_reassigns_records():
    db = FakeDB()
    primary = await _seed_contact(db, name="Primary", email="p@example.com", score=20)
    secondary = await _seed_contact(db, name="Secondary", email="p@example.com", score=5, tags=["vip"])

    await db.activities.insert_one(
        {"contactId": secondary["_id"], "type": "note", "body": "note", "at": NOW}
    )
    await db.deals.insert_one(
        {"contactId": secondary["_id"], "title": "Deal", "clientId": CLIENT_ID}
    )

    result = await merge_contacts(
        db,
        primary_id=str(primary["_id"]),
        secondary_ids=[str(secondary["_id"])],
        user_name="Tester",
    )
    assert result["mergedIds"] == [str(secondary["_id"])]

    merged = await db.contacts.find_one({"_id": primary["_id"]})
    assert "vip" in merged["tags"]
    assert merged["score"] == 20

    activity = await db.activities.find_one({"contactId": primary["_id"]})
    assert activity is not None
    assert await db.contacts.find_one({"_id": secondary["_id"]}) is None


@pytest.mark.asyncio
async def test_import_with_column_mapping():
    db = FakeDB()
    csv_text = "Full Name,Email Address,Mobile\nJane Doe,jane@example.com,9998887777\n"
    result = await import_contacts_with_mapping(
        db,
        client_id=str(CLIENT_ID),
        csv_text=csv_text,
        column_map={"name": "Full Name", "email": "Email Address", "phone": "Mobile"},
    )
    assert result["imported"] == 1
    contact = await db.contacts.find_one({"email": "jane@example.com"})
    assert contact["name"] == "Jane Doe"


@pytest.mark.asyncio
async def test_import_dedupes_by_email():
    db = FakeDB()
    await _seed_contact(db, name="Old", email="jane@example.com")
    csv_text = "Full Name,Email Address\nJane Updated,jane@example.com\n"
    result = await import_contacts_with_mapping(
        db,
        client_id=str(CLIENT_ID),
        csv_text=csv_text,
        column_map={"name": "Full Name", "email": "Email Address"},
        dedupe_by_email=True,
    )
    assert result["updated"] == 1
    assert result["imported"] == 0
    contact = await db.contacts.find_one({"email": "jane@example.com"})
    assert contact["name"] == "Jane Updated"


@pytest.mark.asyncio
async def test_dpdp_export_and_erase():
    db = FakeDB()
    contact = await _seed_contact(db)
    await db.activities.insert_one(
        {"contactId": contact["_id"], "type": "note", "body": "hello", "at": NOW}
    )

    exported = await export_contact_data(db, str(contact["_id"]))
    assert exported["contact"]["email"] == "test@example.com"
    assert len(exported["activities"]) == 1

    result = await erase_contact_data(db, str(contact["_id"]), reason="user request")
    assert result["status"] == "erased"
    assert await db.contacts.find_one({"_id": contact["_id"]}) is None
    assert await db.activities.find_one({"contactId": contact["_id"]}) is None


@pytest.mark.asyncio
async def test_log_message_activity():
    db = FakeDB()
    contact = await _seed_contact(db)
    await log_message_activity(
        db,
        contact_id=str(contact["_id"]),
        channel="whatsapp",
        direction="outbound",
        body="Hello there",
    )
    activity = await db.activities.find_one({"contactId": contact["_id"]})
    assert activity is not None
    assert "WhatsApp" in activity["body"]
