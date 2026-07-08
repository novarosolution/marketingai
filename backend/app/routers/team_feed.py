"""Team activity feed."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.services.team_feed import get_team_feed

router = APIRouter(prefix="/team-feed", tags=["team-feed"])


@router.get("")
async def team_feed(
    client_id: str = Query(..., alias="clientId"),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> dict:
    items = await get_team_feed(db, client_id=client_id, limit=limit)
    return {"items": items}
