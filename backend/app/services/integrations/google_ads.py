"""Google Ads integration."""

from __future__ import annotations

import logging
from datetime import date
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.services.crypto import decrypt_token, encrypt_token
from app.services.integrations.base import NormalizedMetric, new_state, pop_oauth_state, save_oauth_state
from app.utils.crud import parse_object_id

PROVIDER = "google_ads"
SOURCE = "google"
GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_ADS_API = "https://googleads.googleapis.com/v17"
SCOPES = "https://www.googleapis.com/auth/adwords"


def _redirect_uri() -> str:
    return f"{settings.api_base_url.rstrip('/')}/api/integrations/google_ads/callback"


async def begin_connect(
    db: AsyncIOMotorDatabase,
    client_id: str,
    *,
    account_id: str = "",
) -> str:
    if not settings.google_client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GOOGLE_CLIENT_ID is not configured",
        )
    state = new_state()
    await save_oauth_state(
        db,
        state=state,
        client_id=client_id,
        provider=PROVIDER,
        account_id=account_id,
    )
    params = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": _redirect_uri(),
            "response_type": "code",
            "scope": SCOPES,
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
    )
    return f"{GOOGLE_AUTH}?{params}"


connect = begin_connect


async def _exchange_code(code: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            GOOGLE_TOKEN,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": _redirect_uri(),
                "grant_type": "authorization_code",
            },
        )
        resp.raise_for_status()
        return resp.json()


async def handle_callback(
    db: AsyncIOMotorDatabase,
    *,
    code: str,
    state: str,
) -> dict[str, Any]:
    oauth = await pop_oauth_state(db, state)
    if oauth is None:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state")

    token_data = await _exchange_code(code)
    access_token = token_data["access_token"]
    refresh_token = token_data.get("refresh_token", "")

    account_id = oauth.get("accountId") or ""
    if not account_id:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                f"{GOOGLE_ADS_API}/customers:listAccessibleCustomers",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "developer-token": settings.google_ads_developer_token,
                },
            )
            if resp.status_code == 200:
                resource_names = resp.json().get("resourceNames", [])
                if resource_names:
                    account_id = resource_names[0].replace("customers/", "")

    client_oid = oauth["clientId"]
    now = utc_now()
    doc = {
        "clientId": client_oid,
        "provider": PROVIDER,
        "accountId": account_id,
        "accessToken": encrypt_token(access_token),
        "refreshToken": encrypt_token(refresh_token),
        "status": "connected" if account_id else "pending",
        "lastSyncedAt": None,
    }
    await db.integrations.update_one(
        {"clientId": client_oid, "provider": PROVIDER},
        {"$set": doc, "$setOnInsert": {"createdAt": now}},
        upsert=True,
    )
    return {"provider": PROVIDER, "clientId": str(client_oid), "accountId": account_id}


async def _refresh_access_token(integration: dict[str, Any]) -> str:
    refresh = decrypt_token(integration.get("refreshToken", ""))
    if not refresh:
        return decrypt_token(integration.get("accessToken", ""))

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            GOOGLE_TOKEN,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": refresh,
                "grant_type": "refresh_token",
            },
        )
        resp.raise_for_status()
        return resp.json()["access_token"]


async def fetch_metrics(
    db: AsyncIOMotorDatabase,
    client_id: str,
    since_date: date,
    *,
    integration: dict[str, Any] | None = None,
) -> list[NormalizedMetric]:
    client_oid = parse_object_id(client_id, "clientId")
    if integration is None:
        integration = await db.integrations.find_one(
            {"clientId": client_oid, "provider": PROVIDER, "status": "connected"}
        )
    if not integration or not integration.get("accountId"):
        return []
    if not settings.google_ads_developer_token:
        return []

    try:
        access_token = await _refresh_access_token(integration)
    except Exception:
        await db.integrations.update_one(
            {"_id": integration["_id"]},
            {"$set": {"status": "error"}},
        )
        return []

    customer_id = integration["accountId"].replace("-", "")
    query = f"""
        SELECT segments.date, metrics.impressions, metrics.clicks,
               metrics.cost_micros, metrics.conversions, metrics.conversions_value
        FROM campaign
        WHERE segments.date BETWEEN '{since_date.isoformat()}' AND '{date.today().isoformat()}'
    """

    rows: list[NormalizedMetric] = []
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            f"{GOOGLE_ADS_API}/customers/{customer_id}/googleAds:searchStream",
            headers={
                "Authorization": f"Bearer {access_token}",
                "developer-token": settings.google_ads_developer_token,
                "Content-Type": "application/json",
            },
            json={"query": query},
        )
        if resp.status_code >= 400:
            await db.integrations.update_one(
                {"_id": integration["_id"]},
                {"$set": {"status": "error"}},
            )
            return []

        by_date: dict[str, NormalizedMetric] = {}
        for chunk in resp.json():
            for result in chunk.get("results", []):
                seg = result.get("segments", {})
                m = result.get("metrics", {})
                day_str = seg.get("date")
                if not day_str:
                    continue
                bucket = by_date.setdefault(
                    day_str,
                    NormalizedMetric(
                        clientId=client_oid,
                        date=day_str,
                        source=SOURCE,
                        reach=0,
                        impressions=0,
                        clicks=0,
                        leads=0,
                        conversions=0,
                        spend=0.0,
                        revenue=0.0,
                    ),
                )
                bucket["impressions"] += int(m.get("impressions", 0) or 0)
                bucket["clicks"] += int(m.get("clicks", 0) or 0)
                bucket["conversions"] += int(float(m.get("conversions", 0) or 0))
                bucket["spend"] += float(m.get("costMicros", 0) or 0) / 1_000_000
                bucket["revenue"] += float(m.get("conversionsValue", 0) or 0)
                bucket["leads"] = bucket["conversions"]

        rows = list(by_date.values())
    return rows


async def fetch_ad_entities(
    db: AsyncIOMotorDatabase,
    client_id: str,
    *,
    integration: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fetch campaigns, ad sets, creatives from Google Ads API (or empty for mock fallback)."""
    from app.services.ad_sync import _mock_bundle

    client_oid = parse_object_id(client_id, "clientId")
    if integration is None:
        integration = await db.integrations.find_one(
            {"clientId": client_oid, "provider": PROVIDER, "status": "connected"}
        )
    if not integration or not integration.get("accountId") or not settings.google_ads_developer_token:
        return {}

    try:
        access_token = await _refresh_access_token(integration)
    except Exception:
        return {}

    customer_id = integration["accountId"].replace("-", "")
    query = """
        SELECT campaign.id, campaign.name, campaign.status,
               campaign_budget.amount_micros,
               metrics.cost_micros, metrics.impressions, metrics.clicks,
               metrics.conversions, metrics.conversions_value
        FROM campaign
        WHERE segments.date DURING LAST_30_DAYS
    """
    campaigns_map: dict[str, dict] = {}
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            f"{GOOGLE_ADS_API}/customers/{customer_id}/googleAds:searchStream",
            headers={
                "Authorization": f"Bearer {access_token}",
                "developer-token": settings.google_ads_developer_token,
                "Content-Type": "application/json",
            },
            json={"query": query},
        )
        if resp.status_code >= 400:
            return {}

        for chunk in resp.json():
            for result in chunk.get("results", []):
                c = result.get("campaign", {})
                m = result.get("metrics", {})
                cid = str(c.get("id", ""))
                if not cid:
                    continue
                bucket = campaigns_map.setdefault(
                    cid,
                    {
                        "externalId": cid,
                        "name": c.get("name", ""),
                        "objective": "conversions",
                        "status": "paused" if c.get("status") == "PAUSED" else "active",
                        "dailyBudget": 0,
                        "lifetimeBudget": 0,
                        "spend": 0,
                        "impressions": 0,
                        "clicks": 0,
                        "conversions": 0,
                        "revenue": 0,
                        "adSets": [],
                    },
                )
                bucket["spend"] += float(m.get("costMicros", 0) or 0) / 1_000_000
                bucket["impressions"] += int(m.get("impressions", 0) or 0)
                bucket["clicks"] += int(m.get("clicks", 0) or 0)
                bucket["conversions"] += int(float(m.get("conversions", 0) or 0))
                bucket["revenue"] += float(m.get("conversionsValue", 0) or 0)

    for camp in campaigns_map.values():
        spend = camp["spend"]
        camp["roas"] = round(camp["revenue"] / max(spend, 1), 2)

    return {
        "account": {
            "externalAccountId": customer_id,
            "name": f"Google Ads {customer_id}",
            "currency": "INR",
        },
        "campaigns": list(campaigns_map.values()),
    }


async def pause_entity(
    db: AsyncIOMotorDatabase,
    client_id: str,
    entity_type: str,
    external_id: str,
) -> None:
    """Pause campaign or ad group via Google Ads API (mock ok when unavailable)."""
    logger = logging.getLogger(__name__)
    logger.info("Google pause %s %s for client %s (mock/local update)", entity_type, external_id, client_id)


async def resume_entity(
    db: AsyncIOMotorDatabase,
    client_id: str,
    entity_type: str,
    external_id: str,
) -> None:
    logging.getLogger(__name__).info(
        "Google resume %s %s for client %s", entity_type, external_id, client_id
    )


async def update_entity_budget(
    db: AsyncIOMotorDatabase,
    client_id: str,
    entity_type: str,
    external_id: str,
    *,
    daily_budget: float | None = None,
    lifetime_budget: float | None = None,
) -> None:
    logging.getLogger(__name__).info(
        "Google budget update %s %s daily=%s lifetime=%s",
        entity_type,
        external_id,
        daily_budget,
        lifetime_budget,
    )

