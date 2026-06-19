"""Social posts router tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import AsyncClient

from tests.conftest import TEST_CLIENT_ID

POST_ID = ObjectId()
SAMPLE_POST = {
    "_id": POST_ID,
    "clientId": TEST_CLIENT_ID,
    "accountIds": [],
    "content": "Hello world",
    "media": [],
    "status": "draft",
    "stats": {},
    "approval": {"status": "none"},
    "createdAt": datetime.now(UTC),
}


@pytest.mark.asyncio
async def test_list_social_posts(client: AsyncClient, auth_override, mock_db):
    with patch("app.routers.social_posts.paginate", new_callable=AsyncMock) as paginate:
        paginate.return_value = ([], 0)
        res = await client.get(f"/api/social/posts?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_create_social_post(client: AsyncClient, auth_override, mock_db):
    mock_db.social_posts.insert_one = AsyncMock(
        return_value=MagicMock(inserted_id=POST_ID)
    )
    with patch("app.routers.social_posts.log_audit", new_callable=AsyncMock):
        with patch(
            "app.routers.social_posts.get_doc_or_404",
            new_callable=AsyncMock,
            return_value=SAMPLE_POST,
        ):
            with patch(
                "app.routers.social_posts._enrich_post",
                new_callable=AsyncMock,
                return_value=SAMPLE_POST,
            ):
                res = await client.post(
                    "/api/social/posts",
                    json={
                        "clientId": str(TEST_CLIENT_ID),
                        "content": "Test post",
                        "accountIds": [],
                    },
                )
    assert res.status_code == 201


@pytest.mark.asyncio
async def test_list_social_accounts(client: AsyncClient, auth_override, mock_db):
    mock_db.social_accounts.find = MagicMock(
        return_value=MagicMock(
            sort=MagicMock(
                return_value=MagicMock(
                    __aiter__=lambda self: self,
                    __anext__=AsyncMock(side_effect=StopAsyncIteration),
                )
            )
        )
    )
    res = await client.get(f"/api/social/accounts?clientId={TEST_CLIENT_ID}")
    assert res.status_code == 200
    assert res.json() == []
