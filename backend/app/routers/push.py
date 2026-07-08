"""Web push subscription and settings."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import Field

from app.db import get_db
from app.dependencies.auth import CurrentUser, require_role
from app.models.common import MongoModel
from app.services.audit import log_audit
from app.services.push_service import (
    push_configured,
    remove_subscription,
    save_subscription,
    send_push_to_user,
    vapid_public_key,
)

router = APIRouter(prefix="/push", tags=["push"])


class PushSubscriptionPayload(MongoModel):
    endpoint: str
    keys: dict = Field(default_factory=dict)
    expiration_time: int | None = Field(default=None, alias="expirationTime")


class PushSubscribeRequest(MongoModel):
    subscription: PushSubscriptionPayload


class PushUnsubscribeRequest(MongoModel):
    endpoint: str


class PushTestRequest(MongoModel):
    ntype: str = "approval"
    url: str = "/approvals"


@router.get("/vapid-public-key")
async def get_vapid_public_key() -> dict:
    return {"publicKey": vapid_public_key(), "configured": push_configured()}


@router.post("/subscribe", status_code=status.HTTP_204_NO_CONTENT)
async def subscribe_push(
    payload: PushSubscribeRequest,
    request: Request,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    if not push_configured():
        raise HTTPException(status_code=503, detail="Push notifications not configured")
    sub = payload.subscription.model_dump(by_alias=True)
    await save_subscription(
        db,
        user_id=user["_id"],
        team_id=user["teamId"],
        subscription=sub,
        user_agent=request.headers.get("user-agent", ""),
    )
    await log_audit(db, user=user, action="create", resource="push_subscription", resource_id=sub["endpoint"][:80])


@router.post("/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe_push(
    payload: PushUnsubscribeRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    await remove_subscription(db, user_id=user["_id"], endpoint=payload.endpoint)
    await log_audit(db, user=user, action="delete", resource="push_subscription", resource_id=payload.endpoint[:80])


@router.post("/test")
async def test_push(
    payload: PushTestRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    if not push_configured():
        raise HTTPException(status_code=503, detail="Push notifications not configured")
    sent = await send_push_to_user(
        db,
        user_id=str(user["_id"]),
        ntype=payload.ntype,
        title="Novaro AI test notification",
        body="Push is working — tap to open.",
        url=payload.url,
        tag="test",
    )
    return {"sent": sent}


@router.get("/status")
async def push_status(current_user: CurrentUser, db: AsyncIOMotorDatabase = Depends(get_db)) -> dict:
    from app.services.push_service import list_user_subscriptions

    subs = await list_user_subscriptions(db, current_user["_id"])
    return {"configured": push_configured(), "subscriptionCount": len(subs)}
