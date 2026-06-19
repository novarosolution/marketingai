"""SMS delivery via Twilio or mock."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import settings
from app.services.phone import normalize_phone

logger = logging.getLogger(__name__)


class SMSError(Exception):
    pass


async def send_sms(*, to: str, body: str) -> dict[str, Any]:
    phone = normalize_phone(to)
    if not phone:
        raise SMSError("Invalid phone number")
    to_e164 = f"+{phone}"

    provider = (settings.sms_provider or "mock").lower()
    if provider == "mock" or not settings.sms_account_id:
        logger.info("Mock SMS to %s: %s", to_e164, body[:80])
        return {"provider": "mock", "sid": "mock-sms-id"}

    if provider != "twilio":
        raise SMSError(f"Unknown SMS provider: {provider}")

    if not settings.sms_provider_key or not settings.sms_from_number:
        raise SMSError("SMS credentials not configured (SMS_PROVIDER_KEY, SMS_FROM_NUMBER)")

    url = (
        f"https://api.twilio.com/2010-04-01/Accounts/"
        f"{settings.sms_account_id}/Messages.json"
    )
    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.post(
            url,
            auth=(settings.sms_account_id, settings.sms_provider_key),
            data={
                "To": to_e164,
                "From": settings.sms_from_number,
                "Body": body[:1600],
            },
        )
    if res.status_code >= 400:
        raise SMSError(res.text[:400])
    return res.json()
