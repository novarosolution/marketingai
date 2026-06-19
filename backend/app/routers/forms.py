"""Authenticated forms CRUD."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.form import FormCreate, FormRead, FormStatsRead, FormUpdate
from app.services.audit import log_audit
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/forms", tags=["forms"])


def _build_embed_code(form_id: str) -> str:
    base = settings.frontend_origin.rstrip("/")
    return (
        f'<div id="novaro-form-{form_id}"></div>\n'
        f'<script src="{base}/embed/form.js" '
        f'data-form-id="{form_id}" async></script>'
    )


@router.get("", response_model=PaginatedResponse[FormRead])
async def list_forms(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[FormRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    docs, total = await paginate(
        db.forms, query, page, page_size, sort=[("name", 1)]
    )
    return build_paginated_response(docs, total, page, page_size, FormRead)


@router.post("", response_model=FormRead, status_code=status.HTTP_201_CREATED)
async def create_form(
    payload: FormCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FormRead:
    doc = model_to_doc(payload)
    doc["createdAt"] = utc_now()
    result = await db.forms.insert_one(doc)
    fid = str(result.inserted_id)
    embed = _build_embed_code(fid)
    await db.forms.update_one(
        {"_id": result.inserted_id}, {"$set": {"embedCode": embed}}
    )
    await log_audit(
        db,
        user=user,
        action="create",
        resource="forms",
        resource_id=fid,
        client_id=payload.client_id,
    )
    created = await get_doc_or_404(db.forms, fid)
    return FormRead.model_validate(created)


@router.get("/{form_id}", response_model=FormRead)
async def get_form(
    form_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FormRead:
    doc = await get_doc_or_404(db.forms, form_id)
    return FormRead.model_validate(doc)


@router.get("/{form_id}/stats", response_model=FormStatsRead)
async def form_stats(
    form_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FormStatsRead:
    """Lead submissions attributed to this form (via source/tags)."""
    import re
    from datetime import UTC, datetime

    form = await get_doc_or_404(db.forms, form_id)
    cid = form["clientId"]
    fname = form.get("name", "")
    tags = (form.get("settings") or {}).get("tags") or []
    clauses: list[dict] = [{"source": {"$regex": r"form", "$options": "i"}}]
    if fname:
        clauses.append({"source": {"$regex": re.escape(fname), "$options": "i"}})
    if tags:
        clauses.append({"tags": {"$in": tags}})
    query = {"clientId": cid, "$or": clauses}
    count = await db.contacts.count_documents(query)
    month_start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    month_count = await db.contacts.count_documents(
        {**query, "createdAt": {"$gte": month_start}}
    )
    return FormStatsRead(
        formId=form_id,
        submissionCount=count,
        leadsThisMonth=month_count,
    )


@router.patch("/{form_id}", response_model=FormRead)
async def update_form(
    form_id: str,
    payload: FormUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> FormRead:
    existing = await get_doc_or_404(db.forms, form_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        return FormRead.model_validate(existing)
    updates["embedCode"] = _build_embed_code(form_id)
    await db.forms.update_one({"_id": parse_object_id(form_id)}, {"$set": updates})
    await log_audit(
        db,
        user=user,
        action="update",
        resource="forms",
        resource_id=form_id,
        client_id=str(existing.get("clientId", "")),
        meta={"fields": list(updates.keys())},
    )
    doc = await get_doc_or_404(db.forms, form_id)
    return FormRead.model_validate(doc)


@router.delete("/{form_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_form(
    form_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.forms, form_id)
    result = await db.forms.delete_one({"_id": parse_object_id(form_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Form not found")
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="forms",
        resource_id=form_id,
        client_id=str(existing.get("clientId", "")),
    )
