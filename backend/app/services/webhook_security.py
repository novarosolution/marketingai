"""Inbound webhook signature and token verification."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
from urllib.parse import urljoin

from fastapi import HTTPException, Request, status

from app.config import settings

logger = logging.getLogger(__name__)


def verify_hub_challenge(
    *,
    mode: str,
    token: str,
    challenge: str,
    expected_token: str | None = None,
) -> int:
    """Meta/WhatsApp hub verification (GET)."""
    verify = expected_token or settings.meta_webhook_verify_token or settings.whatsapp_verify_token
    if not verify:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Webhook verify token not configured",
        )
    if mode == "subscribe" and hmac.compare_digest(token, verify):
        try:
            return int(challenge)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid challenge") from exc
    raise HTTPException(status_code=403, detail="Verification failed")


async def read_body(request: Request) -> bytes:
    return await request.body()


def verify_meta_signature(body: bytes, signature_header: str | None) -> bool:
    """Verify X-Hub-Signature-256 from Meta (WhatsApp, Pages, Lead Ads)."""
    secret = settings.meta_app_secret
    if not secret:
        if settings.is_production():
            logger.error("META_APP_SECRET required to verify Meta webhooks in prod")
            return False
        logger.warning("META_APP_SECRET not set — rejecting Meta webhook POST")
        return False
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = signature_header[7:]
    computed = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed, expected)


async def require_meta_signature(request: Request) -> bytes:
    body = await read_body(request)
    sig = request.headers.get("X-Hub-Signature-256")
    if not verify_meta_signature(body, sig):
        raise HTTPException(status_code=403, detail="Invalid Meta webhook signature")
    return body


def verify_twilio_signature(
    *,
    url: str,
    params: dict[str, str],
    signature: str | None,
) -> bool:
    """Verify X-Twilio-Signature on inbound SMS webhooks."""
    auth_token = settings.sms_provider_key
    if settings.sms_provider.lower() != "twilio" or not auth_token:
        if settings.is_production():
            return False
        logger.warning("Twilio not configured — rejecting SMS webhook")
        return False
    if not signature:
        return False
    try:
        from twilio.request_validator import RequestValidator

        validator = RequestValidator(auth_token)
        return validator.validate(url, params, signature)
    except ImportError:
        sorted_params = "".join(f"{k}{v}" for k, v in sorted(params.items()))
        digest = hmac.new(
            auth_token.encode(),
            (url + sorted_params).encode(),
            hashlib.sha1,
        ).digest()
        expected = base64.b64encode(digest).decode()
        return hmac.compare_digest(expected, signature)


def verify_msg91_webhook(token: str | None, expected: str | None = None) -> bool:
    """MSG91 inbound webhooks pass a shared auth key as query/header token."""
    secret = expected or settings.msg91_webhook_secret
    if not secret:
        if settings.sms_provider.lower() == "msg91" and settings.sms_provider_key:
            if settings.is_production():
                return False
            logger.warning("MSG91_WEBHOOK_SECRET not set — rejecting inbound SMS webhook")
            return False
        return False
    return bool(token and hmac.compare_digest(token, secret))


def verify_workflow_webhook_key(provided: str, expected: str) -> bool:
    if not expected:
        return False
    return hmac.compare_digest(provided, expected)


def public_webhook_url(path: str) -> str:
    """Absolute URL for provider dashboard registration."""
    base = settings.api_base_url.rstrip("/")
    if not path.startswith("/"):
        path = f"/{path}"
    return f"{base}{path}"
