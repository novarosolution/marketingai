"""Webhook security and payment verification tests."""

from __future__ import annotations

import hashlib
import hmac
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from app.config import settings
from app.services.payment_provider import verify_razorpay_signature, verify_stripe_signature
from app.services.webhook_security import (
    verify_hub_challenge,
    verify_meta_signature,
    verify_msg91_webhook,
    verify_workflow_webhook_key,
)


def test_verify_hub_challenge_success():
    with patch.object(settings, "meta_webhook_verify_token", "test-token"):
        assert verify_hub_challenge(mode="subscribe", token="test-token", challenge="12345") == 12345


def test_verify_hub_challenge_fails():
    with patch.object(settings, "meta_webhook_verify_token", "test-token"):
        with pytest.raises(Exception) as exc:
            verify_hub_challenge(mode="subscribe", token="wrong", challenge="1")
        assert exc.value.status_code == 403


def test_verify_meta_signature():
    secret = "meta-secret"
    body = b'{"entry":[]}'
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    with patch.object(settings, "meta_app_secret", secret):
        assert verify_meta_signature(body, sig) is True
        assert verify_meta_signature(body, "sha256=bad") is False


def test_verify_razorpay_requires_secret():
    body = b"{}"
    with patch.object(settings, "razorpay_key_id", "rzp_test"), patch.object(
        settings, "razorpay_key_secret", "secret"
    ), patch.object(settings, "razorpay_webhook_secret", ""):
        assert verify_razorpay_signature(body, "sig") is False


def test_verify_razorpay_signature_valid():
    body = b'{"event":"payment.captured"}'
    secret = "whsec_test"
    sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    with patch.object(settings, "razorpay_key_id", "rzp_test"), patch.object(
        settings, "razorpay_key_secret", "secret"
    ), patch.object(settings, "razorpay_webhook_secret", secret):
        assert verify_razorpay_signature(body, sig) is True


def test_verify_stripe_requires_secret():
    with patch.object(settings, "stripe_secret_key", "sk_test"), patch.object(
        settings, "stripe_webhook_secret", ""
    ):
        assert verify_stripe_signature(b"{}", "t=1,v1=abc") is False


def test_verify_msg91_webhook():
    with patch.object(settings, "msg91_webhook_secret", "msg91tok"), patch.object(
        settings, "sms_provider", "msg91"
    ), patch.object(settings, "sms_provider_key", "key"):
        assert verify_msg91_webhook("msg91tok") is True
        assert verify_msg91_webhook("wrong") is False


def test_verify_workflow_webhook_key():
    assert verify_workflow_webhook_key("abc", "abc") is True
    assert verify_workflow_webhook_key("abc", "xyz") is False


@pytest.mark.asyncio
async def test_meta_webhook_verify_endpoint(client: AsyncClient):
    with patch.object(settings, "meta_webhook_verify_token", "novaro-verify"):
        res = await client.get(
            "/api/public/webhooks/meta",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "novaro-verify",
                "hub.challenge": "999",
            },
        )
    assert res.status_code == 200
    assert res.json() == 999


@pytest.mark.asyncio
async def test_razorpay_webhook_rejects_bad_signature(client: AsyncClient, mock_db):
    with patch.object(settings, "razorpay_key_id", "rzp_test"), patch.object(
        settings, "razorpay_key_secret", "secret"
    ), patch.object(settings, "razorpay_webhook_secret", "whsec"):
        res = await client.post(
            "/api/public/webhooks/razorpay",
            content=b"{}",
            headers={"X-Razorpay-Signature": "invalid"},
        )
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_meta_webhook_post_rejects_without_signature(client: AsyncClient, mock_db):
    with patch.object(settings, "meta_app_secret", "secret"):
        res = await client.post(
            "/api/public/webhooks/meta",
            json={"entry": []},
        )
    assert res.status_code == 403
