"""Authenticated landing pages CRUD."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.landing_page import LandingPageCreate, LandingPageRead, LandingPageUpdate
from app.services.audit import log_audit
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/landing-pages", tags=["landing-pages"])

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _normalize_slug(slug: str) -> str:
    s = slug.lower().strip().replace(" ", "-")
    s = re.sub(r"[^a-z0-9-]", "", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s


@router.get("", response_model=PaginatedResponse[LandingPageRead])
async def list_landing_pages(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[LandingPageRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    docs, total = await paginate(
        db.landing_pages, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, LandingPageRead)


@router.post("", response_model=LandingPageRead, status_code=status.HTTP_201_CREATED)
async def create_landing_page(
    payload: LandingPageCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> LandingPageRead:
    slug = _normalize_slug(payload.slug)
    if not slug or not SLUG_RE.match(slug):
        raise HTTPException(status_code=400, detail="Invalid slug")
    existing = await db.landing_pages.find_one({"slug": slug})
    if existing:
        raise HTTPException(status_code=409, detail="Slug already in use")

    doc = model_to_doc(payload)
    doc["slug"] = slug
    doc["createdAt"] = utc_now()
    result = await db.landing_pages.insert_one(doc)
    pid = str(result.inserted_id)
    await log_audit(
        db,
        user=user,
        action="create",
        resource="landing_pages",
        resource_id=pid,
        client_id=payload.client_id,
    )
    created = await get_doc_or_404(db.landing_pages, pid)
    return LandingPageRead.model_validate(created)


@router.get("/{page_id}", response_model=LandingPageRead)
async def get_landing_page(
    page_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> LandingPageRead:
    doc = await get_doc_or_404(db.landing_pages, page_id)
    return LandingPageRead.model_validate(doc)


@router.patch("/{page_id}", response_model=LandingPageRead)
async def update_landing_page(
    page_id: str,
    payload: LandingPageUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> LandingPageRead:
    existing = await get_doc_or_404(db.landing_pages, page_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        return LandingPageRead.model_validate(existing)
    if "slug" in updates:
        slug = _normalize_slug(updates["slug"])
        if not slug or not SLUG_RE.match(slug):
            raise HTTPException(status_code=400, detail="Invalid slug")
        clash = await db.landing_pages.find_one(
            {"slug": slug, "_id": {"$ne": parse_object_id(page_id)}}
        )
        if clash:
            raise HTTPException(status_code=409, detail="Slug already in use")
        updates["slug"] = slug
    await db.landing_pages.update_one(
        {"_id": parse_object_id(page_id)}, {"$set": updates}
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="landing_pages",
        resource_id=page_id,
        client_id=str(existing.get("clientId", "")),
        meta={"fields": list(updates.keys())},
    )
    doc = await get_doc_or_404(db.landing_pages, page_id)
    return LandingPageRead.model_validate(doc)


@router.delete("/{page_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_landing_page(
    page_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.landing_pages, page_id)
    result = await db.landing_pages.delete_one({"_id": parse_object_id(page_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Landing page not found")
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="landing_pages",
        resource_id=page_id,
        client_id=str(existing.get("clientId", "")),
    )
