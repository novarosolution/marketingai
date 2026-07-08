"""Execute ad management actions (pause, resume, budget) via platform APIs."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.integrations import google_ads, meta_ads
from app.utils.crud import get_doc_or_404, parse_object_id

logger = logging.getLogger(__name__)

PAUSE_HANDLERS = {
    "meta": meta_ads.pause_entity,
    "google": google_ads.pause_entity,
}
RESUME_HANDLERS = {
    "meta": meta_ads.resume_entity,
    "google": google_ads.resume_entity,
}
BUDGET_HANDLERS = {
    "meta": meta_ads.update_entity_budget,
    "google": google_ads.update_entity_budget,
}


def _require_confirm(confirm: bool, action: str) -> None:
    if not confirm:
        raise HTTPException(
            status_code=400,
            detail=f"Set confirm=true to {action}. This change affects live ad spend.",
        )


async def _provider_for_campaign(db: AsyncIOMotorDatabase, campaign: dict) -> str:
    return campaign.get("provider", "meta")


async def pause_campaign(
    db: AsyncIOMotorDatabase,
    campaign_id: str,
    *,
    confirm: bool,
) -> dict[str, Any]:
    _require_confirm(confirm, "pause this campaign")
    camp = await get_doc_or_404(db.ad_campaigns, campaign_id)
    provider = await _provider_for_campaign(db, camp)
    handler = PAUSE_HANDLERS.get(provider, meta_ads.pause_entity)
    await handler(db, str(camp["clientId"]), "campaign", camp.get("externalId", ""))
    await db.ad_campaigns.update_one(
        {"_id": parse_object_id(campaign_id)},
        {"$set": {"status": "paused", "syncedAt": utc_now()}},
    )
    return {"status": "paused", "campaignId": campaign_id}


async def resume_campaign(
    db: AsyncIOMotorDatabase,
    campaign_id: str,
    *,
    confirm: bool,
) -> dict[str, Any]:
    _require_confirm(confirm, "resume this campaign")
    camp = await get_doc_or_404(db.ad_campaigns, campaign_id)
    provider = await _provider_for_campaign(db, camp)
    handler = RESUME_HANDLERS.get(provider, meta_ads.resume_entity)
    await handler(db, str(camp["clientId"]), "campaign", camp.get("externalId", ""))
    await db.ad_campaigns.update_one(
        {"_id": parse_object_id(campaign_id)},
        {"$set": {"status": "active", "syncedAt": utc_now()}},
    )
    return {"status": "active", "campaignId": campaign_id}


async def update_campaign_budget(
    db: AsyncIOMotorDatabase,
    campaign_id: str,
    *,
    daily_budget: float | None,
    lifetime_budget: float | None,
    confirm: bool,
) -> dict[str, Any]:
    _require_confirm(confirm, "change campaign budget")
    camp = await get_doc_or_404(db.ad_campaigns, campaign_id)
    provider = await _provider_for_campaign(db, camp)
    handler = BUDGET_HANDLERS.get(provider, meta_ads.update_entity_budget)
    await handler(
        db,
        str(camp["clientId"]),
        "campaign",
        camp.get("externalId", ""),
        daily_budget=daily_budget,
        lifetime_budget=lifetime_budget,
    )
    updates: dict[str, Any] = {"syncedAt": utc_now()}
    if daily_budget is not None:
        updates["dailyBudget"] = daily_budget
    if lifetime_budget is not None:
        updates["lifetimeBudget"] = lifetime_budget
    await db.ad_campaigns.update_one({"_id": parse_object_id(campaign_id)}, {"$set": updates})
    return {"campaignId": campaign_id, **updates}


async def pause_ad_set(
    db: AsyncIOMotorDatabase,
    ad_set_id: str,
    *,
    confirm: bool,
) -> dict[str, Any]:
    _require_confirm(confirm, "pause this ad set")
    ad_set = await get_doc_or_404(db.ad_sets, ad_set_id)
    camp = await get_doc_or_404(db.ad_campaigns, str(ad_set["adCampaignId"]))
    provider = camp.get("provider", "meta")
    handler = PAUSE_HANDLERS.get(provider, meta_ads.pause_entity)
    await handler(db, str(ad_set["clientId"]), "ad_set", ad_set.get("externalId", ""))
    await db.ad_sets.update_one(
        {"_id": parse_object_id(ad_set_id)},
        {"$set": {"status": "paused", "syncedAt": utc_now()}},
    )
    return {"status": "paused", "adSetId": ad_set_id}


async def update_ad_set_budget(
    db: AsyncIOMotorDatabase,
    ad_set_id: str,
    *,
    daily_budget: float,
    confirm: bool,
) -> dict[str, Any]:
    _require_confirm(confirm, "change ad set budget")
    ad_set = await get_doc_or_404(db.ad_sets, ad_set_id)
    camp = await get_doc_or_404(db.ad_campaigns, str(ad_set["adCampaignId"]))
    provider = camp.get("provider", "meta")
    handler = BUDGET_HANDLERS.get(provider, meta_ads.update_entity_budget)
    await handler(
        db,
        str(ad_set["clientId"]),
        "ad_set",
        ad_set.get("externalId", ""),
        daily_budget=daily_budget,
    )
    await db.ad_sets.update_one(
        {"_id": parse_object_id(ad_set_id)},
        {"$set": {"dailyBudget": daily_budget, "syncedAt": utc_now()}},
    )
    return {"adSetId": ad_set_id, "dailyBudget": daily_budget}


async def execute_insight_action(
    db: AsyncIOMotorDatabase,
    insight: dict[str, Any],
    *,
    confirm: bool,
) -> dict[str, Any]:
    """Apply an approved insight action to the ad platform."""
    _require_confirm(confirm, "execute this optimization")
    approval = insight.get("approval") or {}
    if approval.get("status") != "approved":
        raise HTTPException(status_code=400, detail="Insight must be approved before execution")

    action = insight.get("action") or {}
    kind = action.get("kind", "")
    target_type = action.get("targetType", "")
    target_id = action.get("targetId", "")
    payload = action.get("payload") or {}

    try:
        if kind == "pause":
            if target_type == "campaign":
                result = await pause_campaign(db, target_id, confirm=True)
            else:
                result = await pause_ad_set(db, target_id, confirm=True)
        elif kind == "resume" and target_type == "campaign":
            result = await resume_campaign(db, target_id, confirm=True)
        elif kind == "budget":
            daily = payload.get("dailyBudget")
            if target_type == "campaign":
                result = await update_campaign_budget(
                    db, target_id, daily_budget=daily, lifetime_budget=None, confirm=True
                )
            else:
                result = await update_ad_set_budget(
                    db, target_id, daily_budget=float(daily or 0), confirm=True
                )
        elif kind in ("shift", "scale"):
            # Budget shift: reduce source, increase target
            if payload.get("reduceAdSetId") and payload.get("dailyBudget"):
                await update_ad_set_budget(
                    db,
                    payload["reduceAdSetId"],
                    daily_budget=float(payload["dailyBudget"]),
                    confirm=True,
                )
            if payload.get("increaseAdSetId") and payload.get("increaseDailyBudget"):
                await update_ad_set_budget(
                    db,
                    payload["increaseAdSetId"],
                    daily_budget=float(payload["increaseDailyBudget"]),
                    confirm=True,
                )
            result = {"shifted": True}
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported action kind: {kind}")

        await db.insights.update_one(
            {"_id": insight["_id"]},
            {"$set": {"execution.status": "done", "execution.executedAt": utc_now()}},
        )
        return result
    except HTTPException:
        raise
    except Exception as exc:
        await db.insights.update_one(
            {"_id": insight["_id"]},
            {"$set": {"execution.status": "failed", "execution.error": str(exc)}},
        )
        raise HTTPException(status_code=502, detail=f"Execution failed: {exc}") from exc
