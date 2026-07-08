"""Funnels router tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from app.dependencies.auth import get_current_user
from app.main import app
from tests.conftest import TEST_CLIENT_ID

FUNNEL_ID = ObjectId()
SAMPLE_FUNNEL = {
    "_id": FUNNEL_ID,
    "clientId": TEST_CLIENT_ID,
    "name": "Lead Funnel",
    "steps": [
        {"id": "s1", "type": "page", "ref": "offer-page", "label": "Landing"},
        {"id": "s2", "type": "form", "ref": str(ObjectId()), "label": "Form"},
    ],
    "createdAt": datetime.now(UTC),
}

MEMBER_USER = {
    "_id": ObjectId(),
    "email": "member@novaro.in",
    "name": "Member",
    "role": "member",
    "teamId": ObjectId(),
}


def _access_patches():
    return patch(
        "app.routers.funnels.assert_client_in_team",
        new_callable=AsyncMock,
        return_value={"_id": TEST_CLIENT_ID},
    )


@pytest.mark.asyncio
async def test_list_funnels_empty(client: AsyncClient, auth_override):
    with _access_patches(), patch(
        "app.routers.funnels.paginate", new_callable=AsyncMock
    ) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get(
            "/api/funnels",
            params={"clientId": str(TEST_CLIENT_ID), "pageSize": 20},
        )
    assert res.status_code == 200
    assert res.json()["items"] == []


@pytest.mark.asyncio
async def test_list_funnels_requires_client(client: AsyncClient, auth_override):
    res = await client.get("/api/funnels")
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_funnel_stats(client: AsyncClient, auth_override, mock_db):
    async def distinct_side_effect(*_args, **_kwargs):
        return [f"s{i}" for i in range(50)]

    mock_db.funnel_events.distinct = AsyncMock(side_effect=distinct_side_effect)

    with _access_patches(), patch(
        "app.routers.funnels.get_doc_or_404",
        new_callable=AsyncMock,
        return_value=SAMPLE_FUNNEL,
    ):
        res = await client.get(f"/api/funnels/{FUNNEL_ID}/stats")

    assert res.status_code == 200
    body = res.json()
    assert body["name"] == "Lead Funnel"
    assert len(body["steps"]) == 2


@pytest.mark.asyncio
async def test_create_funnel(client: AsyncClient, auth_override, mock_db):
    mock_db.funnels.insert_one = AsyncMock(
        return_value=MagicMock(inserted_id=FUNNEL_ID)
    )
    mock_db.funnels.find_one = AsyncMock(return_value=SAMPLE_FUNNEL)
    mock_db.landing_pages.find = MagicMock(
        return_value=MagicMock(
            __aiter__=lambda self: self,
            __anext__=AsyncMock(
                side_effect=[
                    {"slug": "offer-page"},
                    StopAsyncIteration,
                ]
            ),
        )
    )
    form_oid = ObjectId(SAMPLE_FUNNEL["steps"][1]["ref"])
    mock_db.forms.find = MagicMock(
        return_value=MagicMock(
            __aiter__=lambda self: self,
            __anext__=AsyncMock(
                side_effect=[{"_id": form_oid}, StopAsyncIteration]
            ),
        )
    )

    with _access_patches(), patch(
        "app.routers.funnels.log_audit", new_callable=AsyncMock
    ), patch(
        "app.routers.funnels.get_doc_or_404",
        new_callable=AsyncMock,
        return_value=SAMPLE_FUNNEL,
    ):
        res = await client.post(
            "/api/funnels",
            json={
                "clientId": str(TEST_CLIENT_ID),
                "name": "Lead Funnel",
                "steps": SAMPLE_FUNNEL["steps"],
            },
        )

    assert res.status_code == 201
    assert res.json()["name"] == "Lead Funnel"


@pytest.mark.asyncio
async def test_create_funnel_rejects_empty_name(client: AsyncClient, auth_override):
    with _access_patches():
        res = await client.post(
            "/api/funnels",
            json={
                "clientId": str(TEST_CLIENT_ID),
                "name": "   ",
                "steps": SAMPLE_FUNNEL["steps"],
            },
        )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_create_funnel_rejects_missing_step_ref(client: AsyncClient, auth_override):
    with _access_patches():
        res = await client.post(
            "/api/funnels",
            json={
                "clientId": str(TEST_CLIENT_ID),
                "name": "Bad Funnel",
                "steps": [{"id": "s1", "type": "page", "ref": "", "label": "Page"}],
            },
        )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_update_funnel(client: AsyncClient, auth_override, mock_db):
    mock_db.funnels.update_one = AsyncMock()
    updated = {**SAMPLE_FUNNEL, "name": "Renamed"}
    mock_db.landing_pages.find = MagicMock(
        return_value=MagicMock(
            __aiter__=lambda self: self,
            __anext__=AsyncMock(
                side_effect=[{"slug": "offer-page"}, StopAsyncIteration]
            ),
        )
    )
    form_oid = ObjectId(SAMPLE_FUNNEL["steps"][1]["ref"])
    mock_db.forms.find = MagicMock(
        return_value=MagicMock(
            __aiter__=lambda self: self,
            __anext__=AsyncMock(
                side_effect=[{"_id": form_oid}, StopAsyncIteration]
            ),
        )
    )

    with _access_patches(), patch(
        "app.routers.funnels.log_audit", new_callable=AsyncMock
    ), patch(
        "app.routers.funnels.get_doc_or_404",
        new_callable=AsyncMock,
        side_effect=[SAMPLE_FUNNEL, updated],
    ):
        res = await client.patch(
            f"/api/funnels/{FUNNEL_ID}",
            json={"name": "Renamed", "steps": SAMPLE_FUNNEL["steps"]},
        )

    assert res.status_code == 200
    assert res.json()["name"] == "Renamed"


@pytest.mark.asyncio
async def test_delete_funnel(client: AsyncClient, auth_override, mock_db):
    mock_db.funnel_events.delete_many = AsyncMock()
    mock_db.funnels.delete_one = AsyncMock(return_value=MagicMock(deleted_count=1))

    with _access_patches(), patch(
        "app.routers.funnels.log_audit", new_callable=AsyncMock
    ), patch(
        "app.routers.funnels.get_doc_or_404",
        new_callable=AsyncMock,
        return_value=SAMPLE_FUNNEL,
    ):
        res = await client.delete(f"/api/funnels/{FUNNEL_ID}")

    assert res.status_code == 204


@pytest.mark.asyncio
async def test_delete_funnel_forbidden_for_member(client: AsyncClient, mock_db):
    app.dependency_overrides[get_current_user] = lambda: MEMBER_USER
    mock_db.users.find_one = AsyncMock(return_value=MEMBER_USER)

    with _access_patches(), patch(
        "app.routers.funnels.get_doc_or_404",
        new_callable=AsyncMock,
        return_value=SAMPLE_FUNNEL,
    ):
        res = await client.delete(f"/api/funnels/{FUNNEL_ID}")

    assert res.status_code == 403
