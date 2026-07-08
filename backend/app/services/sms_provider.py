"""SMS delivery via Twilio, MSG91, or mock."""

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
    if provider == "mock":
        logger.info("Mock SMS to %s: %s", to_e164, body[:80])
        return {"provider": "mock", "sid": "mock-sms-id"}

    if provider == "twilio":
        return await _send_twilio(to_e164=to_e164, body=body)
    if provider == "msg91":
        return await _send_msg91(to_e164=to_e164, body=body)

    raise SMSError(f"Unknown SMS provider: {provider}")


async def _send_twilio(*, to_e164: str, body: str) -> dict[str, Any]:
    if not settings.sms_account_id or not settings.sms_provider_key or not settings.sms_from_number:
        raise SMSError("Twilio credentials not configured (SMS_ACCOUNT_ID, SMS_PROVIDER_KEY, SMS_FROM_NUMBER)")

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


async def _send_msg91(*, to_e164: str, body: str) -> dict[str, Any]:
    auth_key = settings.sms_provider_key
    sender = settings.sms_from_number
    if not auth_key or not sender:
        raise SMSError("MSG91 credentials not configured (SMS_PROVIDER_KEY, SMS_FROM_NUMBER)")

    mobile = to_e164.lstrip("+")
    if mobile.startswith("91") and len(mobile) > 10:
        mobile = mobile[-10:]

    payload = {
        "route": "4",
        "sender": sender[:6],
        "country": "91",
        "sms": [{"message": body[:1600], "to": [mobile]}],
    }
    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.post(
            "https://control.msg91.com/api/v5/flow/",
            headers={"authkey": auth_key, "Content-Type": "application/json"},
            json=payload,
        )
    if res.status_code >= 400:
        # Fallback to legacy transactional API
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                "https://api.msg91.com/api/sendhttp.php",
                params={
                    "authkey": auth_key,
                    "mobiles": mobile,
                    "message": body[:1600],
                    "sender": sender[:6],
                    "route": "4",
                    "country": "91",
                },
            )
        if res.status_code >= 400:
            raise SMSError(res.text[:400])
        return {"provider": "msg91", "sid": res.text.strip()[:64]}

    data = res.json()
    return {"provider": "msg91", "sid": str(data.get("request_id", data.get("message", "msg91-sent")))}
