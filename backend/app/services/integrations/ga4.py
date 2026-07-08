"""Google Analytics 4 integration."""

from __future__ import annotations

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

PROVIDER = "ga4"
SOURCE = "ga4"
GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GA4_API = "https://analyticsdata.googleapis.com/v1beta"
SCOPES = "https://www.googleapis.com/auth/analytics.readonly"


def _redirect_uri() -> str:
    return f"{settings.api_base_url.rstrip('/')}/api/integrations/ga4/callback"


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
                "https://analyticsadmin.googleapis.com/v1beta/accountSummaries",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if resp.status_code == 200:
                summaries = resp.json().get("accountSummaries", [])
                for summary in summaries:
                    props = summary.get("propertySummaries", [])
                    if props:
                        account_id = props[0].get("property", "").replace("properties/", "")
                        break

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

    try:
        access_token = await _refresh_access_token(integration)
    except Exception:
        await db.integrations.update_one(
            {"_id": integration["_id"]},
            {"$set": {"status": "error"}},
        )
        return []

    property_id = integration["accountId"]
    body = {
        "dateRanges": [
            {"startDate": since_date.isoformat(), "endDate": date.today().isoformat()}
        ],
        "dimensions": [{"name": "date"}],
        "metrics": [
            {"name": "sessions"},
            {"name": "totalUsers"},
            {"name": "screenPageViews"},
            {"name": "conversions"},
            {"name": "purchaseRevenue"},
        ],
    }

    rows: list[NormalizedMetric] = []
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            f"{GA4_API}/properties/{property_id}:runReport",
            headers={"Authorization": f"Bearer {access_token}"},
            json=body,
        )
        if resp.status_code >= 400:
            await db.integrations.update_one(
                {"_id": integration["_id"]},
                {"$set": {"status": "error"}},
            )
            return []

        data = resp.json()
        for row in data.get("rows", []):
            dims = [d.get("value") for d in row.get("dimensionValues", [])]
            mets = [m.get("value") for m in row.get("metricValues", [])]
            if not dims:
                continue
            day_raw = dims[0]
            day_str = f"{day_raw[:4]}-{day_raw[4:6]}-{day_raw[6:8]}" if len(day_raw) == 8 else day_raw
            sessions = int(float(mets[0])) if len(mets) > 0 else 0
            users = int(float(mets[1])) if len(mets) > 1 else 0
            pageviews = int(float(mets[2])) if len(mets) > 2 else 0
            conversions = int(float(mets[3])) if len(mets) > 3 else 0
            revenue = float(mets[4]) if len(mets) > 4 else 0.0

            rows.append(
                NormalizedMetric(
                    clientId=client_oid,
                    date=day_str,
                    source=SOURCE,
                    reach=users,
                    impressions=pageviews,
                    clicks=sessions,
                    leads=conversions,
                    conversions=conversions,
                    spend=0.0,
                    revenue=revenue,
                )
            )
    return rows
