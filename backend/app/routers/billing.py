"""Agency subscription and per-client usage billing."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import require_role
from app.models.billing import BillingUsageResponse, SubscriptionRead
from app.services.billing import (
    compute_client_usage_rows,
    compute_team_usage,
    get_or_create_subscription,
)

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/subscription", response_model=SubscriptionRead)
async def get_subscription(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SubscriptionRead:
    return await get_or_create_subscription(db, user["teamId"])


@router.get("/usage", response_model=BillingUsageResponse)
async def get_usage(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BillingUsageResponse:
    sub = await get_or_create_subscription(db, user["teamId"])
    team_usage = await compute_team_usage(db, user["teamId"])
    clients = await compute_client_usage_rows(db, user["teamId"])
    return BillingUsageResponse(
        teamUsage=team_usage,
        limits=sub.limits,
        clients=clients,
    )
