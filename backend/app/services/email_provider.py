"""Email delivery via Resend, SendGrid, or Brevo."""

from __future__ import annotations

import logging
from typing import Literal

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

ProviderName = Literal["resend", "sendgrid", "brevo", "mock"]


class EmailDeliveryError(Exception):
    pass


def _provider() -> ProviderName:
    p = (settings.email_provider or "mock").lower()
    if p in ("resend", "sendgrid", "brevo", "mock"):
        return p  # type: ignore[return-value]
    return "mock"


async def send_email(
    *,
    to: str,
    subject: str,
    html: str,
    from_email: str | None = None,
) -> dict:
    return await send_email_with_attachment(
        to=to,
        subject=subject,
        html=html,
        from_email=from_email,
    )


async def send_email_with_attachment(
    *,
    to: str,
    subject: str,
    html: str,
    from_email: str | None = None,
    attachment_bytes: bytes | None = None,
    attachment_name: str = "report.pdf",
) -> dict:
    provider = _provider()
    sender = from_email or settings.email_from or "noreply@novaro.in"

    if provider == "mock":
        logger.info(
            "Mock email to %s: %s%s",
            to,
            subject[:60],
            f" (+{len(attachment_bytes or b'')} byte attachment)" if attachment_bytes else "",
        )
        return {"provider": "mock", "id": "mock-id"}

    import base64

    if provider == "resend":
        if not settings.email_provider_key:
            raise EmailDeliveryError("EMAIL_PROVIDER_KEY not configured")
        payload: dict = {"from": sender, "to": [to], "subject": subject, "html": html}
        if attachment_bytes:
            payload["attachments"] = [
                {"filename": attachment_name, "content": base64.b64encode(attachment_bytes).decode()}
            ]
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {settings.email_provider_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
        if res.status_code >= 400:
            raise EmailDeliveryError(res.text[:300])
        return res.json()

    if provider == "sendgrid":
        if not settings.email_provider_key:
            raise EmailDeliveryError("EMAIL_PROVIDER_KEY not configured")
        sg_payload: dict = {
            "personalizations": [{"to": [{"email": to}]}],
            "from": {"email": sender},
            "subject": subject,
            "content": [{"type": "text/html", "value": html}],
        }
        if attachment_bytes:
            sg_payload["attachments"] = [
                {
                    "content": base64.b64encode(attachment_bytes).decode(),
                    "filename": attachment_name,
                    "type": "application/pdf",
                    "disposition": "attachment",
                }
            ]
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                "https://api.sendgrid.com/v3/mail/send",
                headers={
                    "Authorization": f"Bearer {settings.email_provider_key}",
                    "Content-Type": "application/json",
                },
                json=sg_payload,
            )
        if res.status_code >= 400:
            raise EmailDeliveryError(res.text[:300])
        return {"provider": "sendgrid", "status": res.status_code}

    if provider == "brevo":
        if not settings.email_provider_key:
            raise EmailDeliveryError("EMAIL_PROVIDER_KEY not configured")
        brevo_payload: dict = {
            "sender": {"email": sender, "name": "Novaro"},
            "to": [{"email": to}],
            "subject": subject,
            "htmlContent": html,
        }
        if attachment_bytes:
            brevo_payload["attachment"] = [
                {"content": base64.b64encode(attachment_bytes).decode(), "name": attachment_name}
            ]
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={
                    "api-key": settings.email_provider_key,
                    "Content-Type": "application/json",
                },
                json=brevo_payload,
            )
        if res.status_code >= 400:
            raise EmailDeliveryError(res.text[:300])
        return res.json()

    raise EmailDeliveryError(f"Unknown provider: {provider}")
