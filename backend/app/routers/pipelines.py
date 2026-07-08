"""CRM pipelines API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.pipeline import PipelineCreate, PipelineRead, PipelineUpdate
from app.services.audit import log_audit
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/pipelines", tags=["pipelines"])

DEFAULT_STAGES = ["Qualified", "Proposal", "Negotiation", "Verbal Yes"]


@router.get("", response_model=PaginatedResponse[PipelineRead])
async def list_pipelines(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[PipelineRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    docs, total = await paginate(
        db.pipelines, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, PipelineRead)


@router.post("", response_model=PipelineRead, status_code=status.HTTP_201_CREATED)
async def create_pipeline(
    payload: PipelineCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PipelineRead:
    doc = model_to_doc(payload)
    if not doc.get("stages"):
        doc["stages"] = DEFAULT_STAGES
    if not doc.get("stageAutomations"):
        doc["stageAutomations"] = [
            {
                "stage": doc["stages"][1] if len(doc["stages"]) > 1 else doc["stages"][0],
                "action": "create_task",
                "config": {"title": "Follow up on proposal", "dueDays": 3},
            }
        ]
    doc.setdefault("rottingDays", 14)
    doc["createdAt"] = utc_now()
    result = await db.pipelines.insert_one(doc)
    pid = str(result.inserted_id)
    await log_audit(
        db,
        user=user,
        action="create",
        resource="pipelines",
        resource_id=pid,
        client_id=payload.client_id,
    )
    created = await get_doc_or_404(db.pipelines, pid)
    return PipelineRead.model_validate(created)


@router.get("/{pipeline_id}", response_model=PipelineRead)
async def get_pipeline(
    pipeline_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PipelineRead:
    doc = await get_doc_or_404(db.pipelines, pipeline_id)
    return PipelineRead.model_validate(doc)


@router.patch("/{pipeline_id}", response_model=PipelineRead)
async def update_pipeline(
    pipeline_id: str,
    payload: PipelineUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PipelineRead:
    existing = await get_doc_or_404(db.pipelines, pipeline_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        return PipelineRead.model_validate(existing)
    await db.pipelines.update_one(
        {"_id": parse_object_id(pipeline_id)}, {"$set": updates}
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="pipelines",
        resource_id=pipeline_id,
        client_id=str(existing.get("clientId", "")),
        meta={"fields": list(updates.keys())},
    )
    doc = await get_doc_or_404(db.pipelines, pipeline_id)
    return PipelineRead.model_validate(doc)


@router.delete("/{pipeline_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_pipeline(
    pipeline_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.pipelines, pipeline_id)
    open_deals = await db.deals.count_documents(
        {"pipelineId": parse_object_id(pipeline_id), "status": "open"}
    )
    if open_deals:
        raise HTTPException(
            status_code=400,
            detail=f"Pipeline has {open_deals} open deal(s). Close or reassign them first.",
        )
    result = await db.pipelines.delete_one({"_id": parse_object_id(pipeline_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="pipelines",
        resource_id=pipeline_id,
        client_id=str(existing.get("clientId", "")),
    )
