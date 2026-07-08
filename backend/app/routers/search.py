"""Global search API — grouped results for command palette."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import Field

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.common import MongoModel
from app.services.global_search import global_search as run_global_search

router = APIRouter(prefix="/search", tags=["search"])


class SearchHit(MongoModel):
    id: str
    label: str
    subtitle: str = ""
    href: str
    meta: dict | None = None


class SearchGroup(MongoModel):
    id: str
    label: str
    items: list[SearchHit]


class GlobalSearchResponse(MongoModel):
    query: str
    groups: list[SearchGroup] = Field(default_factory=list)


@router.get("", response_model=GlobalSearchResponse)
async def search_global(
    q: str = Query(..., min_length=1),
    client_id: str | None = Query(None, alias="clientId"),
    limit: int = Query(5, ge=1, le=10),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> GlobalSearchResponse:
    """Search contacts, deals, clients, campaigns, and content."""
    groups = await run_global_search(
        db, user, q, client_id=client_id, limit=limit
    )
    return GlobalSearchResponse(query=q, groups=groups)
