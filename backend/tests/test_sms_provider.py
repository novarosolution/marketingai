"""SMS provider tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.sms_provider import SMSError, send_sms


@pytest.mark.asyncio
async def test_send_sms_mock():
    with patch("app.services.sms_provider.settings") as cfg:
        cfg.sms_provider = "mock"
        result = await send_sms(to="9876543210", body="Hello")
    assert result["provider"] == "mock"


@pytest.mark.asyncio
async def test_send_sms_msg91():
    with patch("app.services.sms_provider.settings") as cfg:
        cfg.sms_provider = "msg91"
        cfg.sms_provider_key = "auth-key"
        cfg.sms_from_number = "NOVARO"
        mock_res = MagicMock(status_code=200, json=lambda: {"request_id": "req-1"})
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_res)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        with patch("app.services.sms_provider.httpx.AsyncClient", return_value=mock_client):
            result = await send_sms(to="9876543210", body="Test SMS")
    assert result["provider"] == "msg91"


@pytest.mark.asyncio
async def test_send_sms_invalid_phone():
    with pytest.raises(SMSError):
        await send_sms(to="", body="Hi")
