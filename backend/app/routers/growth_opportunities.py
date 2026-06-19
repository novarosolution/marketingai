"""Growth opportunity engine — weekly client scans and draft actions."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.growth_opportunity import (
    GrowthOpportunityRead,
    OpportunityDraftActionResponse,
    OpportunityScanResponse,
)
from app.services.ai_proposals import create_proposal
from app.services.audit import log_audit
from app.services.client_access import assert_client_in_team
from app.services.opportunity_engine import scan_client_opportunities
from app.utils.crud import build_paginated_response, get_doc_or_404, paginate, parse_object_id, serialize_doc

router = APIRouter(prefix="/growth/opportunities", tags=["growth"])


@router.get("", response_model=PaginatedResponse[GrowthOpportunityRead])
async def list_opportunities(
    client_id: str = Query(..., alias="clientId"),
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50, alias="pageSize"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PaginatedResponse[GrowthOpportunityRead]:
    await assert_client_in_team(db, user, client_id)
    query: dict = {"clientId": parse_object_id(client_id)}
    if status_filter:
        query["status"] = status_filter
    docs, total = await paginate(
        db.client_opportunities, query, page, page_size, sort=[("priority", 1), ("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, GrowthOpportunityRead)


@router.post("/scan", response_model=OpportunityScanResponse)
async def scan_opportunities(
    client_id: str = Query(..., alias="clientId"),
    force: bool = Query(False),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> OpportunityScanResponse:
    """Run (or return cached) weekly opportunity scan for a client."""
    await assert_client_in_team(db, user, client_id)
    result = await scan_client_opportunities(
        db, client_id=client_id, user=user, force=force
    )
    await log_audit(
        db,
        user=user,
        action="create",
        resource="opportunity_scan",
        resource_id=result.get("scanId", client_id),
        client_id=client_id,
        meta={"count": len(result.get("opportunities", [])), "force": force},
    )
    opps = [GrowthOpportunityRead.model_validate(serialize_doc(o)) for o in result["opportunities"]]
    return OpportunityScanResponse(
        clientId=client_id,
        weekOf=result["weekOf"],
        scanId=result["scanId"],
        opportunities=opps,
        trace=result.get("trace", {}),
        contextUsed=result.get("contextUsed"),
    )


@router.post("/{opportunity_id}/draft-action", response_model=OpportunityDraftActionResponse)
async def draft_opportunity_action(
    opportunity_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> OpportunityDraftActionResponse:
    """One-click draft — creates a pending ai_proposal (human approval required)."""
    opp = await get_doc_or_404(db.client_opportunities, opportunity_id)
    client_id = str(opp["clientId"])
    await assert_client_in_team(db, user, client_id)

    if opp.get("status") == "dismissed":
        raise HTTPException(status_code=400, detail="Opportunity was dismissed")
    if opp.get("proposalId"):
        return OpportunityDraftActionResponse(
            opportunityId=opportunity_id,
            proposalId=str(opp["proposalId"]),
            proposalLabel=opp.get("draftAction", {}).get("label", ""),
        )

    draft = opp.get("draftAction") or {}
    kind = draft.get("kind") or "save_email_draft"
    label = draft.get("label") or opp.get("title", "Growth action")
    payload = draft.get("payload") or {}
    payload.setdefault("opportunityId", opportunity_id)
    payload.setdefault("reasoning", opp.get("reasoning", ""))

    proposal = await create_proposal(
        db,
        client_id=client_id,
        kind=kind,
        label=label,
        payload=payload,
        user=user,
        source="opportunity_engine",
    )
    pid = str(proposal["_id"])
    await db.client_opportunities.update_one(
        {"_id": opp["_id"]},
        {"$set": {"status": "drafted", "proposalId": pid}},
    )
    await log_audit(
        db,
        user=user,
        action="create",
        resource="ai_proposal",
        resource_id=pid,
        client_id=client_id,
        meta={"opportunityId": opportunity_id, "kind": kind},
    )
    return OpportunityDraftActionResponse(
        opportunityId=opportunity_id,
        proposalId=pid,
        proposalLabel=label,
    )


@router.post("/{opportunity_id}/dismiss", response_model=GrowthOpportunityRead)
async def dismiss_opportunity(
    opportunity_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> GrowthOpportunityRead:
    opp = await get_doc_or_404(db.client_opportunities, opportunity_id)
    await assert_client_in_team(db, user, str(opp["clientId"]))
    await db.client_opportunities.update_one(
        {"_id": opp["_id"]},
        {"$set": {"status": "dismissed", "dismissedAt": utc_now()}},
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="client_opportunity",
        resource_id=opportunity_id,
        client_id=str(opp["clientId"]),
        meta={"status": "dismissed"},
    )
    updated = await get_doc_or_404(db.client_opportunities, opportunity_id)
    return GrowthOpportunityRead.model_validate(serialize_doc(updated))
