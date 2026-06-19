"""Meta (Facebook/Instagram) Ads integration."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx
from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.services.crypto import decrypt_token, encrypt_token
from app.services.integrations.base import (
    NormalizedMetric,
    parse_meta_actions,
    pop_oauth_state,
    save_oauth_state,
    new_state,
)
from app.utils.crud import parse_object_id

PROVIDER = "meta"
SOURCE = "meta"
META_API = "https://graph.facebook.com/v21.0"
SCOPES = "ads_read,ads_management,business_management"


def _redirect_uri() -> str:
    return f"{settings.api_base_url.rstrip('/')}/api/integrations/meta/callback"


async def begin_connect(
    db: AsyncIOMotorDatabase,
    client_id: str,
    *,
    account_id: str = "",
) -> str:
    if not settings.meta_app_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="META_APP_ID is not configured",
        )
    state = new_state()
    await save_oauth_state(
        db, state=state, client_id=client_id, provider=PROVIDER, account_id=account_id
    )
    params = urlencode(
        {
            "client_id": settings.meta_app_id,
            "redirect_uri": _redirect_uri(),
            "state": state,
            "scope": SCOPES,
            "response_type": "code",
        }
    )
    return f"https://www.facebook.com/v21.0/dialog/oauth?{params}"


connect = begin_connect


async def handle_callback(
    db: AsyncIOMotorDatabase,
    *,
    code: str,
    state: str,
) -> dict[str, Any]:
    oauth = await pop_oauth_state(db, state)
    if oauth is None:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state")

    async with httpx.AsyncClient(timeout=30) as client:
        token_resp = await client.get(
            f"{META_API}/oauth/access_token",
            params={
                "client_id": settings.meta_app_id,
                "client_secret": settings.meta_app_secret,
                "redirect_uri": _redirect_uri(),
                "code": code,
            },
        )
        token_resp.raise_for_status()
        token_data = token_resp.json()
        access_token = token_data["access_token"]

        account_id = oauth.get("accountId") or ""
        if not account_id:
            acct_resp = await client.get(
                f"{META_API}/me/adaccounts",
                params={
                    "access_token": access_token,
                    "fields": "account_id,name",
                    "limit": 1,
                },
            )
            acct_resp.raise_for_status()
            accounts = acct_resp.json().get("data", [])
            if not accounts:
                raise HTTPException(
                    status_code=400,
                    detail="No Meta ad accounts found for this user",
                )
            account_id = accounts[0]["account_id"]

    client_oid = oauth["clientId"]
    now = utc_now()
    doc = {
        "clientId": client_oid,
        "provider": PROVIDER,
        "accountId": account_id,
        "accessToken": encrypt_token(access_token),
        "refreshToken": "",
        "status": "connected",
        "lastSyncedAt": None,
    }
    await db.integrations.update_one(
        {"clientId": client_oid, "provider": PROVIDER},
        {"$set": doc, "$setOnInsert": {"createdAt": now}},
        upsert=True,
    )
    return {"provider": PROVIDER, "clientId": str(client_oid), "accountId": account_id}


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
    if not integration:
        return []

    access_token = decrypt_token(integration.get("accessToken", ""))
    account_id = integration.get("accountId", "")
    if not access_token or not account_id:
        return []

    until = date.today()
    params = {
        "access_token": access_token,
        "fields": "impressions,reach,clicks,spend,actions,action_values",
        "time_increment": 1,
        "time_range": (
            f'{{"since":"{since_date.isoformat()}","until":"{until.isoformat()}"}}'
        ),
        "level": "account",
        "limit": 500,
    }

    rows: list[NormalizedMetric] = []
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(
            f"{META_API}/{account_id}/insights",
            params=params,
        )
        if resp.status_code >= 400:
            await db.integrations.update_one(
                {"_id": integration["_id"]},
                {"$set": {"status": "error"}},
            )
            return []

        for item in resp.json().get("data", []):
            day_str = item.get("date_start")
            if not day_str:
                continue
            leads, conversions = parse_meta_actions(item.get("actions"))
            revenue = 0.0
            for av in item.get("action_values") or []:
                if av.get("action_type") in ("purchase", "offsite_conversion.fb_pixel_purchase"):
                    revenue += float(av.get("value", 0))

            rows.append(
                NormalizedMetric(
                    clientId=client_oid,
                    date=day_str,
                    source=SOURCE,
                    reach=int(item.get("reach", 0) or 0),
                    impressions=int(item.get("impressions", 0) or 0),
                    clicks=int(item.get("clicks", 0) or 0),
                    leads=leads,
                    conversions=conversions,
                    spend=float(item.get("spend", 0) or 0),
                    revenue=revenue,
                )
            )
    return rows


async def fetch_ad_entities(
    db: AsyncIOMotorDatabase,
    client_id: str,
    *,
    integration: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fetch campaigns, ad sets, ads from Meta Marketing API."""
    client_oid = parse_object_id(client_id, "clientId")
    if integration is None:
        integration = await db.integrations.find_one(
            {"clientId": client_oid, "provider": PROVIDER, "status": "connected"}
        )
    if not integration:
        return {}

    access_token = decrypt_token(integration.get("accessToken", ""))
    account_id = integration.get("accountId", "")
    if not access_token or not account_id:
        return {}

    campaigns: list[dict] = []
    async with httpx.AsyncClient(timeout=60) as client:
        camp_resp = await client.get(
            f"{META_API}/{account_id}/campaigns",
            params={
                "access_token": access_token,
                "fields": "id,name,objective,status,daily_budget,lifetime_budget,start_time,stop_time",
                "limit": 100,
            },
        )
        if camp_resp.status_code >= 400:
            return {}

        for camp in camp_resp.json().get("data", []):
            cid = camp["id"]
            ins_resp = await client.get(
                f"{META_API}/{cid}/insights",
                params={
                    "access_token": access_token,
                    "fields": "spend,impressions,clicks,actions,action_values",
                    "date_preset": "last_30d",
                },
            )
            spend, impressions, clicks, conversions, revenue = 0.0, 0, 0, 0, 0.0
            if ins_resp.status_code < 400:
                ins_data = ins_resp.json().get("data", [])
                if ins_data:
                    row = ins_data[0]
                    spend = float(row.get("spend", 0) or 0)
                    impressions = int(row.get("impressions", 0) or 0)
                    clicks = int(row.get("clicks", 0) or 0)
                    leads, conversions = parse_meta_actions(row.get("actions"))
                    conversions = conversions or leads
                    for av in row.get("action_values") or []:
                        if av.get("action_type") in (
                            "purchase",
                            "offsite_conversion.fb_pixel_purchase",
                        ):
                            revenue += float(av.get("value", 0))

            ad_sets = []
            sets_resp = await client.get(
                f"{META_API}/{cid}/adsets",
                params={
                    "access_token": access_token,
                    "fields": "id,name,status,daily_budget,targeting",
                    "limit": 50,
                },
            )
            if sets_resp.status_code < 400:
                for ad_set in sets_resp.json().get("data", []):
                    creatives = []
                    ads_resp = await client.get(
                        f"{META_API}/{ad_set['id']}/ads",
                        params={
                            "access_token": access_token,
                            "fields": "id,name,status,creative{title,body,call_to_action_type,thumbnail_url}",
                            "limit": 20,
                        },
                    )
                    if ads_resp.status_code < 400:
                        for ad in ads_resp.json().get("data", []):
                            cr = ad.get("creative") or {}
                            creatives.append(
                                {
                                    "externalId": ad["id"],
                                    "name": ad.get("name", ""),
                                    "status": ad.get("status", "ACTIVE").lower(),
                                    "headline": cr.get("title", ""),
                                    "body": cr.get("body", ""),
                                    "cta": cr.get("call_to_action_type", ""),
                                    "mediaUrls": [cr["thumbnail_url"]]
                                    if cr.get("thumbnail_url")
                                    else [],
                                }
                            )
                    ad_sets.append(
                        {
                            "externalId": ad_set["id"],
                            "name": ad_set.get("name", ""),
                            "status": "paused"
                            if ad_set.get("status") == "PAUSED"
                            else "active",
                            "dailyBudget": float(ad_set.get("daily_budget", 0) or 0) / 100,
                            "spend": 0,
                            "impressions": 0,
                            "clicks": 0,
                            "conversions": 0,
                            "cpa": 0,
                            "roas": 0,
                            "targetingSummary": str(ad_set.get("targeting", ""))[:120],
                            "creatives": creatives,
                        }
                    )

            status_val = "paused" if camp.get("status") == "PAUSED" else "active"
            campaigns.append(
                {
                    "externalId": cid,
                    "name": camp.get("name", ""),
                    "objective": camp.get("objective", ""),
                    "status": status_val,
                    "dailyBudget": float(camp.get("daily_budget", 0) or 0) / 100,
                    "lifetimeBudget": float(camp.get("lifetime_budget", 0) or 0) / 100,
                    "spend": spend,
                    "impressions": impressions,
                    "clicks": clicks,
                    "conversions": conversions,
                    "revenue": revenue,
                    "roas": round(revenue / max(spend, 1), 2),
                    "startDate": (camp.get("start_time") or "")[:10] or None,
                    "endDate": (camp.get("stop_time") or "")[:10] or None,
                    "adSets": ad_sets,
                }
            )

    acct_resp_data = {}
    async with httpx.AsyncClient(timeout=30) as client:
        ar = await client.get(
            f"{META_API}/{account_id}",
            params={"access_token": access_token, "fields": "name,currency,timezone_name"},
        )
        if ar.status_code < 400:
            acct_resp_data = ar.json()

    return {
        "account": {
            "externalAccountId": account_id,
            "name": acct_resp_data.get("name", "Meta Ad Account"),
            "currency": acct_resp_data.get("currency", "INR"),
            "timezone": acct_resp_data.get("timezone_name", "Asia/Kolkata"),
        },
        "campaigns": campaigns,
    }


async def pause_entity(
    db: AsyncIOMotorDatabase,
    client_id: str,
    entity_type: str,
    external_id: str,
) -> None:
    """Pause campaign or ad set on Meta."""
    import logging

    client_oid = parse_object_id(client_id, "clientId")
    integration = await db.integrations.find_one(
        {"clientId": client_oid, "provider": PROVIDER, "status": "connected"}
    )
    if not integration:
        logging.getLogger(__name__).info("Meta pause %s %s (local only)", entity_type, external_id)
        return

    access_token = decrypt_token(integration.get("accessToken", ""))
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{META_API}/{external_id}",
            params={"access_token": access_token, "status": "PAUSED"},
        )
        if resp.status_code >= 400:
            logging.getLogger(__name__).warning("Meta pause failed: %s", resp.text)


async def resume_entity(
    db: AsyncIOMotorDatabase,
    client_id: str,
    entity_type: str,
    external_id: str,
) -> None:
    client_oid = parse_object_id(client_id, "clientId")
    integration = await db.integrations.find_one(
        {"clientId": client_oid, "provider": PROVIDER, "status": "connected"}
    )
    if not integration:
        return
    access_token = decrypt_token(integration.get("accessToken", ""))
    async with httpx.AsyncClient(timeout=30) as client:
        await client.post(
            f"{META_API}/{external_id}",
            params={"access_token": access_token, "status": "ACTIVE"},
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
    client_oid = parse_object_id(client_id, "clientId")
    integration = await db.integrations.find_one(
        {"clientId": client_oid, "provider": PROVIDER, "status": "connected"}
    )
    if not integration:
        return
    access_token = decrypt_token(integration.get("accessToken", ""))
    params: dict[str, Any] = {"access_token": access_token}
    if daily_budget is not None:
        params["daily_budget"] = int(daily_budget * 100)
    if lifetime_budget is not None:
        params["lifetime_budget"] = int(lifetime_budget * 100)
    async with httpx.AsyncClient(timeout=30) as client:
        await client.post(f"{META_API}/{external_id}", params=params)

