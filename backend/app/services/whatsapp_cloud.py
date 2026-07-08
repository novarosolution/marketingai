"""WhatsApp Business Cloud API client."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import settings
from app.services.phone import normalize_phone

logger = logging.getLogger(__name__)

GRAPH = "https://graph.facebook.com/v21.0"


class WhatsAppError(Exception):
    pass


async def send_whatsapp_text(*, to: str, body: str) -> dict[str, Any]:
    phone = normalize_phone(to)
    if not phone:
        raise WhatsAppError("Invalid phone number")

    if not settings.whatsapp_token or not settings.whatsapp_phone_id:
        logger.info("Mock WhatsApp to %s: %s", phone, body[:80])
        return {"provider": "mock", "messages": [{"id": "mock-wa-id"}]}

    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "text",
        "text": {"body": body[:4096]},
    }
    url = f"{GRAPH}/{settings.whatsapp_phone_id}/messages"
    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.post(
            url,
            headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
            json=payload,
        )
    if res.status_code >= 400:
        raise WhatsAppError(res.text[:400])
    return res.json()


async def send_whatsapp_template(
    *,
    to: str,
    template_name: str,
    language: str = "en",
    variables: list[str] | None = None,
) -> dict[str, Any]:
    phone = normalize_phone(to)
    if not phone:
        raise WhatsAppError("Invalid phone number")

    if not settings.whatsapp_token or not settings.whatsapp_phone_id:
        logger.info("Mock WA template %s to %s", template_name, phone)
        return {"provider": "mock", "messages": [{"id": "mock-wa-tpl"}]}

    components: list[dict] = []
    if variables:
        components.append(
            {
                "type": "body",
                "parameters": [{"type": "text", "text": v} for v in variables],
            }
        )
    payload: dict[str, Any] = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language},
        },
    }
    if components:
        payload["template"]["components"] = components

    url = f"{GRAPH}/{settings.whatsapp_phone_id}/messages"
    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.post(
            url,
            headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
            json=payload,
        )
    if res.status_code >= 400:
        raise WhatsAppError(res.text[:400])
    return res.json()
