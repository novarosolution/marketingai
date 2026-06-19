"""Integrations hub — unified status for all providers."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.settings import IntegrationHubItem
from app.utils.crud import parse_object_id


async def build_integrations_hub(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str | None,
    team_id,
) -> list[IntegrationHubItem]:
    items: list[IntegrationHubItem] = []
    client_oid = parse_object_id(client_id, "clientId") if client_id else None

    oauth_providers = [
        ("meta", "Meta Ads", "meta"),
        ("google_ads", "Google Ads", "google_ads"),
        ("ga4", "Google Analytics 4", "ga4"),
    ]
    for kind, label, connect in oauth_providers:
        doc = None
        if client_oid:
            doc = await db.integrations.find_one(
                {"clientId": client_oid, "provider": kind},
                {"accessToken": 0, "refreshToken": 0},
            )
        status = "disconnected"
        last_sync = None
        account_id = ""
        integration_id = None
        connect_url = None
        disconnect_url = None
        if doc:
            status = doc.get("status", "connected")
            last_sync = doc.get("lastSyncedAt")
            account_id = doc.get("accountId", "")
            integration_id = str(doc["_id"])
            disconnect_url = f"/api/integrations/{integration_id}"
        elif client_id:
            connect_url = f"/api/integrations/{connect}/connect?clientId={client_id}"
        items.append(
            IntegrationHubItem(
                kind=kind,
                label=label,
                status=status if doc else "disconnected",
                clientId=client_id,
                accountId=account_id,
                integrationId=integration_id,
                lastSyncedAt=last_sync,
                connectUrl=connect_url,
                disconnectUrl=disconnect_url,
            )
        )

    wa_ok = settings.whatsapp_configured()
    items.append(
        IntegrationHubItem(
            kind="whatsapp",
            label="WhatsApp Business",
            status="configured" if wa_ok else "disconnected",
            clientId=client_id,
            detail=(
                "Cloud API configured"
                if wa_ok
                else "Set WHATSAPP_TOKEN + WHATSAPP_PHONE_ID in env"
            ),
        )
    )

    email_ok = settings.email_configured()
    items.append(
        IntegrationHubItem(
            kind="email",
            label=f"Email ({settings.email_provider})",
            status="configured" if email_ok else "disconnected",
            clientId=client_id,
            detail=settings.email_from if email_ok else "Set EMAIL_PROVIDER + EMAIL_PROVIDER_KEY",
        )
    )

    pay_ok = bool(settings.razorpay_key_id or settings.stripe_secret_key)
    pay_provider = settings.default_payment_provider
    items.append(
        IntegrationHubItem(
            kind="payments",
            label=f"Payments ({pay_provider})",
            status="configured" if pay_ok else "disconnected",
            clientId=client_id,
            detail="Razorpay/Stripe for client invoices",
        )
    )

    gcal_doc = None
    if client_oid:
        gcal_doc = await db.integrations.find_one(
            {"clientId": client_oid, "provider": "google_ads"},
            {"accessToken": 0, "refreshToken": 0},
        )
    items.append(
        IntegrationHubItem(
            kind="google_calendar",
            label="Google Calendar",
            status="connected" if gcal_doc else "disconnected",
            clientId=client_id,
            lastSyncedAt=gcal_doc.get("lastSyncedAt") if gcal_doc else None,
            detail="Uses Google Ads OAuth token" if gcal_doc else "Connect Google Ads first",
            connectUrl=(
                f"/api/integrations/google_ads/connect?clientId={client_id}"
                if client_id and not gcal_doc
                else None
            ),
        )
    )

    webhook_query: dict = {"teamId": team_id}
    if client_oid:
        webhook_query = {
            "$or": [{"teamId": team_id}, {"clientId": client_oid}],
        }
    webhook_count = await db.webhook_configs.count_documents(
        {**webhook_query, "active": True}
    )
    last_webhook = await db.webhook_configs.find_one(
        webhook_query, sort=[("lastTriggeredAt", -1)]
    )
    items.append(
        IntegrationHubItem(
            kind="webhooks",
            label="Webhooks / Zapier",
            status="connected" if webhook_count else "disconnected",
            clientId=client_id,
            detail=f"{webhook_count} active endpoint(s)",
            lastSyncedAt=last_webhook.get("lastTriggeredAt") if last_webhook else None,
        )
    )

    return items
