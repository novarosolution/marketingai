"""CRM contacts router tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID, TEST_USER_ID

SAMPLE_CONTACT = {
    "_id": ObjectId(),
    "clientId": TEST_CLIENT_ID,
    "name": "Rajesh Patel",
    "email": "rajesh@example.com",
    "phone": "9876543210",
    "whatsapp": "9876543210",
    "source": "Meta Lead Form",
    "tags": ["meta-ads"],
    "lifecycleStage": "lead",
    "score": 25,
    "ownerId": TEST_USER_ID,
    "lastActivityAt": datetime.now(UTC),
    "customFields": {},
    "createdAt": datetime.now(UTC),
}


@pytest.mark.asyncio
async def test_list_contacts_empty(client: AsyncClient, auth_override):
    with patch("app.routers.contacts.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get("/api/contacts", params={"pageSize": 20})

    assert res.status_code == 200
    body = res.json()
    assert body["items"] == []
    assert body["total"] == 0


@pytest.mark.asyncio
async def test_list_contacts_with_filters(client: AsyncClient, auth_override):
    with patch("app.routers.contacts.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([SAMPLE_CONTACT], 1)
        res = await client.get(
            "/api/contacts",
            params={
                "clientId": str(TEST_CLIENT_ID),
                "lifecycleStage": "lead",
                "tag": "meta-ads",
                "ownerId": str(TEST_USER_ID),
                "q": "rajesh",
            },
        )

    assert res.status_code == 200
    assert len(res.json()["items"]) == 1
    paginate.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_contact(client: AsyncClient, auth_override, mock_db):
    mock_db.contacts.insert_one = AsyncMock(
        return_value=MagicMock(inserted_id=SAMPLE_CONTACT["_id"])
    )
    mock_db.contacts.find_one = AsyncMock(return_value=SAMPLE_CONTACT)

    with patch("app.routers.contacts.log_audit", new_callable=AsyncMock):
        res = await client.post(
            "/api/contacts",
            json={
                "clientId": str(TEST_CLIENT_ID),
                "name": "Rajesh Patel",
                "email": "rajesh@example.com",
                "lifecycleStage": "lead",
            },
        )

    assert res.status_code == 201
    assert res.json()["name"] == "Rajesh Patel"


@pytest.mark.asyncio
async def test_get_contact(client: AsyncClient, auth_override, mock_db):
    mock_db.contacts.find_one = AsyncMock(return_value=SAMPLE_CONTACT)

    with patch(
        "app.utils.crud.get_doc_or_404",
        new_callable=AsyncMock,
        return_value=SAMPLE_CONTACT,
    ):
        res = await client.get(f"/api/contacts/{SAMPLE_CONTACT['_id']}")

    assert res.status_code == 200
    assert res.json()["email"] == "rajesh@example.com"


@pytest.mark.asyncio
async def test_list_duplicates(client: AsyncClient, auth_override):
    with patch(
        "app.routers.contacts.find_duplicate_groups",
        new_callable=AsyncMock,
        return_value=[{"matchReason": "email", "contacts": []}],
    ):
        res = await client.get(
            "/api/contacts/duplicates",
            params={"clientId": str(TEST_CLIENT_ID)},
        )
    assert res.status_code == 200
    assert "groups" in res.json()


@pytest.mark.asyncio
async def test_merge_contacts(client: AsyncClient, auth_override, mock_db):
    primary_id = str(SAMPLE_CONTACT["_id"])
    secondary_id = str(ObjectId())
    with (
        patch("app.routers.contacts.merge_contacts", new_callable=AsyncMock) as merge,
        patch("app.routers.contacts.log_audit", new_callable=AsyncMock),
        patch(
            "app.routers.contacts.get_doc_or_404",
            new_callable=AsyncMock,
            return_value=SAMPLE_CONTACT,
        ),
    ):
        merge.return_value = {"primaryId": primary_id, "mergedIds": [secondary_id], "contact": SAMPLE_CONTACT}
        res = await client.post(
            "/api/contacts/merge",
            json={"primaryId": primary_id, "secondaryIds": [secondary_id]},
        )
    assert res.status_code == 200
    assert res.json()["mergedIds"] == [secondary_id]
