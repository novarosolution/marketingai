"""AI action proposals — approve before execute; send/spend need confirm."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.ai_assistant import AIProposalRead, ProposalExecuteRequest, ProposalReviewNote
from app.models.common import PaginatedResponse, utc_now
from app.services.ai_proposals import execute_proposal
from app.utils.crud import build_paginated_response, get_doc_or_404, paginate, parse_object_id

router = APIRouter(prefix="/ai/proposals", tags=["ai-proposals"])


@router.get("", response_model=PaginatedResponse[AIProposalRead])
async def list_proposals(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    status_filter: str | None = Query(None, alias="status"),
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PaginatedResponse[AIProposalRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    if status_filter:
        query["status"] = status_filter

    docs, total = await paginate(
        db.ai_proposals, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, AIProposalRead)


@router.get("/{proposal_id}", response_model=AIProposalRead)
async def get_proposal(
    proposal_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AIProposalRead:
    doc = await get_doc_or_404(db.ai_proposals, proposal_id)
    return AIProposalRead.model_validate(doc)


@router.post("/{proposal_id}/approve", response_model=AIProposalRead)
async def approve_proposal(
    proposal_id: str,
    payload: ProposalReviewNote,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AIProposalRead:
    doc = await get_doc_or_404(db.ai_proposals, proposal_id)
    if doc.get("status") != "pending":
        raise HTTPException(status_code=400, detail="Proposal is not pending")
    now = utc_now()
    await db.ai_proposals.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "status": "approved",
                "reviewedBy": str(user["_id"]),
                "reviewedAt": now,
                "reviewNote": payload.note,
            }
        },
    )
    updated = await get_doc_or_404(db.ai_proposals, proposal_id)
    return AIProposalRead.model_validate(updated)


@router.post("/{proposal_id}/reject", response_model=AIProposalRead)
async def reject_proposal(
    proposal_id: str,
    payload: ProposalReviewNote,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AIProposalRead:
    doc = await get_doc_or_404(db.ai_proposals, proposal_id)
    if doc.get("status") != "pending":
        raise HTTPException(status_code=400, detail="Proposal is not pending")
    now = utc_now()
    await db.ai_proposals.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "status": "rejected",
                "reviewedBy": str(user["_id"]),
                "reviewedAt": now,
                "reviewNote": payload.note,
            }
        },
    )
    updated = await get_doc_or_404(db.ai_proposals, proposal_id)
    return AIProposalRead.model_validate(updated)


@router.post("/{proposal_id}/execute")
async def execute_proposal_endpoint(
    proposal_id: str,
    payload: ProposalExecuteRequest,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    doc = await get_doc_or_404(db.ai_proposals, proposal_id)
    return await execute_proposal(db, doc, confirm=payload.confirm)
