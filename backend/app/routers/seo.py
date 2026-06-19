"""SEO keywords, on-page audit, and GBP management."""

from __future__ import annotations

import random

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.gbp_profile import (
    GbpPostCreate,
    GbpProfileRead,
    SeoAuditRequest,
    SeoAuditResponse,
)
from app.models.seo_keyword import SeoKeywordCreate, SeoKeywordRead
from app.services.audit import log_audit
from app.services.gbp_api import create_gbp_post, get_or_create_profile, sync_gbp_from_google
from app.services.seo_audit import audit_url
from app.services.seo_rank_tracker import refresh_keyword_ranks
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
    serialize_doc,
)

router = APIRouter(prefix="/seo", tags=["seo"])


# --- Keywords ---


@router.get("/keywords", response_model=PaginatedResponse[SeoKeywordRead])
async def list_keywords(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    q: str | None = None,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[SeoKeywordRead]:
    query: dict = {"clientId": parse_object_id(client_id, "clientId")}
    if q:
        query["keyword"] = {"$regex": q, "$options": "i"}
    docs, total = await paginate(
        db.seo_keywords, query, page, page_size, sort=[("rank", 1), ("keyword", 1)]
    )
    return build_paginated_response(docs, total, page, page_size, SeoKeywordRead)


@router.post("/keywords", response_model=SeoKeywordRead, status_code=status.HTTP_201_CREATED)
async def add_keyword(
    payload: SeoKeywordCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SeoKeywordRead:
    rank = random.randint(5, 45)
    history = [{"date": utc_now().date().isoformat(), "rank": rank}]
    doc = {
        "clientId": parse_object_id(payload.client_id),
        "keyword": payload.keyword.strip(),
        "rank": rank,
        "change": 0,
        "volume": random.randint(100, 5000),
        "url": payload.url,
        "history": history,
        "updatedAt": utc_now(),
    }
    result = await db.seo_keywords.insert_one(doc)
    kid = str(result.inserted_id)
    await log_audit(
        db, user=user, action="create", resource="seo_keywords",
        resource_id=kid, client_id=payload.client_id,
    )
    return SeoKeywordRead.model_validate(await get_doc_or_404(db.seo_keywords, kid))


@router.delete("/keywords/{keyword_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_keyword(
    keyword_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    await get_doc_or_404(db.seo_keywords, keyword_id)
    await db.seo_keywords.delete_one({"_id": parse_object_id(keyword_id)})
    await log_audit(
        db, user=user, action="delete", resource="seo_keywords", resource_id=keyword_id
    )


@router.post("/keywords/refresh")
async def refresh_ranks(
    client_id: str = Query(..., alias="clientId"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, int]:
    count = await refresh_keyword_ranks(db, client_id=client_id)
    await log_audit(
        db, user=user, action="refresh", resource="seo_keywords", client_id=client_id
    )
    return {"updated": count}


# --- Audit ---


@router.post("/audit", response_model=SeoAuditResponse)
async def run_seo_audit(
    payload: SeoAuditRequest,
    _user: dict = Depends(require_role("member")),
) -> SeoAuditResponse:
    if not payload.url.strip():
        raise HTTPException(status_code=400, detail="URL required")
    return await audit_url(payload.url.strip())


# --- GBP ---


@router.get("/gbp/profile", response_model=GbpProfileRead)
async def get_gbp_profile(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> GbpProfileRead:
    doc = await get_or_create_profile(db, client_id)
    return GbpProfileRead.model_validate(serialize_doc(doc))


@router.post("/gbp/sync", response_model=GbpProfileRead)
async def sync_gbp(
    client_id: str = Query(..., alias="clientId"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> GbpProfileRead:
    doc = await sync_gbp_from_google(db, client_id)
    await log_audit(
        db, user=user, action="sync", resource="gbp_profiles", client_id=client_id
    )
    return GbpProfileRead.model_validate(serialize_doc(doc))


@router.post("/gbp/posts")
async def publish_gbp_post(
    payload: GbpPostCreate,
    client_id: str = Query(..., alias="clientId"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    post = await create_gbp_post(
        db,
        client_id=client_id,
        summary=payload.summary,
        call_to_action=payload.call_to_action,
    )
    await log_audit(
        db, user=user, action="post", resource="gbp_profiles", client_id=client_id
    )
    return post


@router.get("/gbp/reviews")
async def list_gbp_reviews(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> list[dict]:
    doc = await get_or_create_profile(db, client_id)
    return doc.get("reviews") or []


@router.get("/gbp/insights")
async def get_gbp_insights(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> dict:
    doc = await get_or_create_profile(db, client_id)
    return doc.get("insights") or {}
