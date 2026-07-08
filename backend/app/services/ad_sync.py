"""Sync ad accounts, campaigns, ad sets, and creatives from integrations."""

from __future__ import annotations

import logging
import random
import uuid
from datetime import date, timedelta
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.integrations import google_ads, meta_ads
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)

ENTITY_FETCHERS = {
    "meta": meta_ads.fetch_ad_entities,
    "google_ads": google_ads.fetch_ad_entities,
}


async def upsert_ad_entities(
    db: AsyncIOMotorDatabase,
    client_id: str,
    provider: str,
    bundle: dict[str, Any],
) -> dict[str, int]:
    """Upsert account + campaigns + ad sets + creatives from provider bundle."""
    client_oid = parse_object_id(client_id)
    now = utc_now()
    counts = {"accounts": 0, "campaigns": 0, "adSets": 0, "creatives": 0}

    account = bundle.get("account") or {}
    if account:
        acct_doc = {
            "clientId": client_oid,
            "provider": "meta" if provider == "meta" else "google",
            "externalAccountId": account.get("externalAccountId", ""),
            "name": account.get("name", "Ad Account"),
            "currency": account.get("currency", "INR"),
            "timezone": account.get("timezone", "Asia/Kolkata"),
            "status": account.get("status", "active"),
            "lastSyncedAt": now,
        }
        result = await db.ad_accounts.update_one(
            {"clientId": client_oid, "externalAccountId": acct_doc["externalAccountId"]},
            {"$set": acct_doc, "$setOnInsert": {"createdAt": now}},
            upsert=True,
        )
        if result.upserted_id:
            account_id = result.upserted_id
        else:
            existing = await db.ad_accounts.find_one(
                {"clientId": client_oid, "externalAccountId": acct_doc["externalAccountId"]}
            )
            account_id = existing["_id"]
        counts["accounts"] += 1
    else:
        existing = await db.ad_accounts.find_one({"clientId": client_oid})
        if not existing:
            return counts
        account_id = existing["_id"]

    for camp in bundle.get("campaigns") or []:
        camp_doc = {
            "clientId": client_oid,
            "adAccountId": account_id,
            "provider": "meta" if provider == "meta" else "google",
            "externalId": camp["externalId"],
            "name": camp["name"],
            "objective": camp.get("objective", ""),
            "status": camp.get("status", "active"),
            "dailyBudget": camp.get("dailyBudget", 0),
            "lifetimeBudget": camp.get("lifetimeBudget", 0),
            "spend": camp.get("spend", 0),
            "impressions": camp.get("impressions", 0),
            "clicks": camp.get("clicks", 0),
            "conversions": camp.get("conversions", 0),
            "revenue": camp.get("revenue", 0),
            "roas": camp.get("roas", 0),
            "startDate": camp.get("startDate"),
            "endDate": camp.get("endDate"),
            "syncedAt": now,
        }
        result = await db.ad_campaigns.update_one(
            {"clientId": client_oid, "externalId": camp_doc["externalId"]},
            {"$set": camp_doc, "$setOnInsert": {"createdAt": now}},
            upsert=True,
        )
        if result.upserted_id:
            camp_id = result.upserted_id
        else:
            doc = await db.ad_campaigns.find_one(
                {"clientId": client_oid, "externalId": camp_doc["externalId"]}
            )
            camp_id = doc["_id"]
        counts["campaigns"] += 1

        for ad_set in camp.get("adSets") or []:
            set_doc = {
                "clientId": client_oid,
                "adCampaignId": camp_id,
                "externalId": ad_set["externalId"],
                "name": ad_set["name"],
                "status": ad_set.get("status", "active"),
                "dailyBudget": ad_set.get("dailyBudget", 0),
                "spend": ad_set.get("spend", 0),
                "impressions": ad_set.get("impressions", 0),
                "clicks": ad_set.get("clicks", 0),
                "conversions": ad_set.get("conversions", 0),
                "cpa": ad_set.get("cpa", 0),
                "roas": ad_set.get("roas", 0),
                "targetingSummary": ad_set.get("targetingSummary", ""),
                "syncedAt": now,
            }
            result = await db.ad_sets.update_one(
                {"clientId": client_oid, "externalId": set_doc["externalId"]},
                {"$set": set_doc, "$setOnInsert": {"createdAt": now}},
                upsert=True,
            )
            if result.upserted_id:
                set_id = result.upserted_id
            else:
                doc = await db.ad_sets.find_one(
                    {"clientId": client_oid, "externalId": set_doc["externalId"]}
                )
                set_id = doc["_id"]
            counts["adSets"] += 1

            for creative in ad_set.get("creatives") or []:
                cr_doc = {
                    "clientId": client_oid,
                    "adSetId": set_id,
                    "externalId": creative["externalId"],
                    "name": creative.get("name", ""),
                    "status": creative.get("status", "active"),
                    "headline": creative.get("headline", ""),
                    "body": creative.get("body", ""),
                    "cta": creative.get("cta", ""),
                    "mediaUrls": creative.get("mediaUrls", []),
                    "syncedAt": now,
                }
                await db.ad_creatives.update_one(
                    {"clientId": client_oid, "externalId": cr_doc["externalId"]},
                    {"$set": cr_doc, "$setOnInsert": {"createdAt": now}},
                    upsert=True,
                )
                counts["creatives"] += 1

    return counts


async def sync_client_ads(db: AsyncIOMotorDatabase, client_id: str) -> dict[str, Any]:
    """Pull ad hierarchy for a client from connected integrations or mock."""
    client_oid = parse_object_id(client_id)
    integrations = await db.integrations.find(
        {"clientId": client_oid, "provider": {"$in": ["meta", "google_ads"]}, "status": "connected"}
    ).to_list(10)

    totals = {"accounts": 0, "campaigns": 0, "adSets": 0, "creatives": 0, "providers": []}

    if not integrations:
        bundle = _mock_bundle(client_id)
        counts = await upsert_ad_entities(db, client_id, "meta", bundle)
        for k, v in counts.items():
            totals[k] = totals.get(k, 0) + v
        totals["providers"].append("mock")
        return totals

    for integration in integrations:
        provider = integration["provider"]
        fetcher = ENTITY_FETCHERS.get(provider)
        if not fetcher:
            continue
        try:
            bundle = await fetcher(db, client_id, integration=integration)
            if not bundle:
                bundle = _mock_bundle(client_id, provider=provider)
            counts = await upsert_ad_entities(db, client_id, provider, bundle)
            for k, v in counts.items():
                totals[k] = totals.get(k, 0) + v
            totals["providers"].append(provider)
            await db.integrations.update_one(
                {"_id": integration["_id"]},
                {"$set": {"lastSyncedAt": utc_now()}},
            )
        except Exception:
            logger.exception("Ad sync failed for %s / %s", client_id, provider)

    return totals


async def sync_all_ads(db: AsyncIOMotorDatabase) -> dict[str, Any]:
    client_ids = await db.clients.distinct("_id")
    synced = 0
    totals = {"accounts": 0, "campaigns": 0, "adSets": 0, "creatives": 0}
    for cid in client_ids:
        try:
            result = await sync_client_ads(db, str(cid))
            synced += 1
            for k in totals:
                totals[k] += result.get(k, 0)
        except Exception:
            logger.exception("Ad sync failed for client %s", cid)
    return {"clientsSynced": synced, **totals}


def _mock_bundle(client_id: str, provider: str = "meta") -> dict[str, Any]:
    """Generate realistic mock ad hierarchy for demo."""
    rng = random.Random(hash(client_id) % 2**32)
    today = date.today()
    prov = "meta" if provider == "meta" else "google"

    campaigns = []
    templates = [
        ("Lead Gen — Meta Prospecting", "leads", 2500),
        ("Retargeting — Website Visitors", "conversions", 1800),
        ("Google Search — Brand + Generic", "conversions", 3500),
        ("Awareness — Reels/Display", "awareness", 1200),
    ]
    for i, (name, objective, daily) in enumerate(templates[:3]):
        spend = round(daily * rng.uniform(0.55, 1.35) * 14, 2)
        conversions = rng.randint(5, 80)
        revenue = round(spend * rng.uniform(1.2, 4.5), 2)
        ad_sets = []
        for j in range(rng.randint(2, 3)):
            set_spend = round(spend * rng.uniform(0.25, 0.55), 2)
            set_conv = max(1, int(conversions * rng.uniform(0.2, 0.5)))
            set_revenue = round(set_spend * rng.uniform(0.8, 5.0), 2)
            creatives = [
                {
                    "externalId": f"cr-{uuid.uuid4().hex[:8]}",
                    "name": f"Creative {j + 1}A",
                    "headline": "Grow faster with Novaro",
                    "body": "Performance marketing for Gujarat SMBs.",
                    "cta": "LEARN_MORE",
                    "mediaUrls": [],
                },
                {
                    "externalId": f"cr-{uuid.uuid4().hex[:8]}",
                    "name": f"Creative {j + 1}B",
                    "headline": "Book a free strategy call",
                    "body": "Limited slots this week.",
                    "cta": "SIGN_UP",
                    "mediaUrls": [],
                },
            ]
            ad_sets.append(
                {
                    "externalId": f"as-{uuid.uuid4().hex[:8]}",
                    "name": f"{name} — Ad Set {j + 1}",
                    "status": "active" if rng.random() > 0.15 else "paused",
                    "dailyBudget": round(daily * rng.uniform(0.3, 0.6), 2),
                    "spend": set_spend,
                    "impressions": rng.randint(8000, 120000),
                    "clicks": rng.randint(200, 4000),
                    "conversions": set_conv,
                    "cpa": round(set_spend / max(set_conv, 1), 2),
                    "roas": round(set_revenue / max(set_spend, 1), 2),
                    "targetingSummary": "Ahmedabad · 25-45 · Interests: marketing",
                    "creatives": creatives,
                }
            )
        campaigns.append(
            {
                "externalId": f"camp-{uuid.uuid4().hex[:8]}",
                "name": name,
                "objective": objective,
                "status": "active" if i < 2 else "paused",
                "dailyBudget": daily,
                "lifetimeBudget": 0,
                "spend": spend,
                "impressions": sum(s["impressions"] for s in ad_sets),
                "clicks": sum(s["clicks"] for s in ad_sets),
                "conversions": conversions,
                "revenue": revenue,
                "roas": round(revenue / max(spend, 1), 2),
                "startDate": (today - timedelta(days=30)).isoformat(),
                "endDate": None,
                "adSets": ad_sets,
            }
        )

    return {
        "account": {
            "externalAccountId": f"act-{client_id[:8]}",
            "name": "Demo Ad Account",
            "currency": "INR",
            "timezone": "Asia/Kolkata",
            "status": "active",
            "provider": prov,
        },
        "campaigns": campaigns,
    }
