"""Google OAuth service tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from fastapi import HTTPException

from app.services.google_oauth import begin_google_login, handle_google_login
from tests.fake_mongo import FakeDB

USER_ID = ObjectId()


@pytest.mark.asyncio
async def test_begin_google_login_not_configured():
    db = FakeDB()
    with patch("app.services.google_oauth.settings") as cfg:
        cfg.google_configured.return_value = False
        with pytest.raises(HTTPException) as exc:
            await begin_google_login(db)
        assert exc.value.status_code == 503


@pytest.mark.asyncio
async def test_begin_google_login_returns_url():
    db = FakeDB()
    with (
        patch("app.services.google_oauth.settings") as cfg,
        patch("app.services.google_oauth.save_oauth_state", new_callable=AsyncMock),
        patch("app.services.google_oauth.new_state", return_value="state123"),
    ):
        cfg.google_configured.return_value = True
        cfg.google_client_id = "cid"
        cfg.api_base_url = "http://localhost:8000"
        url = await begin_google_login(db)
    assert "accounts.google.com" in url
    assert "state=state123" in url


@pytest.mark.asyncio
async def test_handle_google_login_unknown_email():
    db = FakeDB()
    db.users = MagicMock()
    db.users.find_one = AsyncMock(return_value=None)

    with (
        patch(
            "app.services.google_oauth.pop_oauth_state",
            new_callable=AsyncMock,
            return_value={"clientId": ""},
        ),
        patch(
            "app.services.google_oauth._exchange_code",
            new_callable=AsyncMock,
            return_value={"access_token": "tok"},
        ),
        patch("app.services.google_oauth.httpx.AsyncClient") as client_cls,
    ):
        client = AsyncMock()
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=None)
        client.get = AsyncMock(
            return_value=MagicMock(status_code=200, json=lambda: {"email": "unknown@test.in"})
        )
        client_cls.return_value = client

        with pytest.raises(HTTPException) as exc:
            await handle_google_login(db, code="c", state="s")
        assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_handle_google_login_success():
    db = FakeDB()
    user = {"_id": USER_ID, "email": "priya@novaro.in", "role": "founder"}
    db.users = MagicMock()
    db.users.find_one = AsyncMock(return_value=user)

    with (
        patch(
            "app.services.google_oauth.pop_oauth_state",
            new_callable=AsyncMock,
            return_value={"clientId": ""},
        ),
        patch(
            "app.services.google_oauth._exchange_code",
            new_callable=AsyncMock,
            return_value={"access_token": "tok"},
        ),
        patch("app.services.google_oauth.httpx.AsyncClient") as client_cls,
    ):
        client = AsyncMock()
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=None)
        client.get = AsyncMock(
            return_value=MagicMock(
                status_code=200, json=lambda: {"email": "priya@novaro.in"}
            )
        )
        client_cls.return_value = client

        result = await handle_google_login(db, code="c", state="s")
    assert result["email"] == "priya@novaro.in"
