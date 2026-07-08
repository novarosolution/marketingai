"""Shared types and helpers for ad platform integrations."""

from __future__ import annotations

import secrets
from datetime import date
from typing import Any, TypedDict

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.integration import IntegrationProvider


class NormalizedMetric(TypedDict):
    clientId: ObjectId
    date: str
    source: str
    reach: int
    impressions: int
    clicks: int
    leads: int
    conversions: int
    spend: float
    revenue: float


def empty_metric(
    client_oid: ObjectId,
    day: date,
    source: str,
) -> NormalizedMetric:
    return NormalizedMetric(
        clientId=client_oid,
        date=day.isoformat(),
        source=source,
        reach=0,
        impressions=0,
        clicks=0,
        leads=0,
        conversions=0,
        spend=0.0,
        revenue=0.0,
    )


def parse_meta_actions(actions: list[dict[str, Any]] | None) -> tuple[int, int]:
    """Extract leads and conversions from Meta actions array."""
    leads = 0
    conversions = 0
    if not actions:
        return leads, conversions
    lead_types = {"lead", "onsite_conversion.lead_grouped", "offsite_conversion.fb_pixel_lead"}
    conv_types = {
        "purchase",
        "offsite_conversion.fb_pixel_purchase",
        "omni_purchase",
        "complete_registration",
    }
    for action in actions:
        action_type = action.get("action_type", "")
        value = int(float(action.get("value", 0)))
        if action_type in lead_types:
            leads += value
        if action_type in conv_types:
            conversions += value
    return leads, conversions


async def save_oauth_state(
    db: AsyncIOMotorDatabase,
    *,
    state: str,
    client_id: str,
    provider: IntegrationProvider,
    account_id: str = "",
) -> None:
    await db.oauth_states.insert_one(
        {
            "state": state,
            "clientId": ObjectId(client_id),
            "provider": provider,
            "accountId": account_id,
        }
    )


async def pop_oauth_state(
    db: AsyncIOMotorDatabase,
    state: str,
) -> dict[str, Any] | None:
    doc = await db.oauth_states.find_one_and_delete({"state": state})
    return doc


def new_state() -> str:
    return secrets.token_urlsafe(32)
