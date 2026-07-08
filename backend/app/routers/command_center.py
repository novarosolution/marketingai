"""Daily AI command center API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import require_role
from app.models.command_center import (
    AttentionActionRequest,
    CommandCenterLayout,
    CommandCenterLayoutPatch,
    CommandCenterResponse,
)
from app.models.ai_assistant import ProposalReviewNote
from app.services.audit import log_audit
from app.services.command_center.briefing import generate_agency_morning_briefing, get_user_layout, save_user_layout
from app.services.command_center.service import get_command_center
from app.utils.crud import get_doc_or_404

router = APIRouter(prefix="/command-center", tags=["command-center"])


@router.get("", response_model=CommandCenterResponse)
async def load_command_center(
    refresh: bool = Query(default=False, description="Regenerate morning briefing on demand"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CommandCenterResponse:
    return await get_command_center(db, user=user, refresh_briefing=refresh)


@router.post("/briefing/refresh", response_model=CommandCenterResponse)
async def refresh_briefing(
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CommandCenterResponse:
    await generate_agency_morning_briefing(db, team_id=user["teamId"], user=user, force=True)
    await log_audit(
        db,
        user=user,
        action="execute",
        resource="command_center_briefing",
        resource_id="refresh",
    )
    return await get_command_center(db, user=user, refresh_briefing=False)


@router.patch("/layout", response_model=CommandCenterLayout)
async def patch_layout(
    payload: CommandCenterLayoutPatch,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CommandCenterLayout:
    layout = await get_user_layout(db, user["_id"])
    if payload.card_order is not None:
        layout.card_order = payload.card_order
    if payload.hidden_cards is not None:
        layout.hidden_cards = payload.hidden_cards
    if payload.dismiss_item_id and payload.dismiss_item_id not in layout.dismissed_ids:
        layout.dismissed_ids.append(payload.dismiss_item_id)
    if payload.snooze_item_id and payload.snooze_until:
        layout.snoozed_until[payload.snooze_item_id] = payload.snooze_until
    saved = await save_user_layout(db, user["_id"], layout)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="command_center_layout",
        meta={"dismissed": payload.dismiss_item_id, "snoozed": payload.snooze_item_id},
    )
    return saved


@router.post("/attention/{item_id}/action")
async def attention_action(
    item_id: str,
    payload: AttentionActionRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    """One-click actions — approve opens proposal review; all sends stay approval-gated."""
    if payload.action == "approve":
        pid = payload.proposal_id
        if not pid and item_id.startswith("proposal:"):
            pid = item_id.split(":", 1)[1]
        if not pid:
            raise HTTPException(status_code=400, detail="proposalId required for approve")
        doc = await get_doc_or_404(db.ai_proposals, pid)
        if doc.get("status") != "pending":
            raise HTTPException(status_code=400, detail="Proposal is not pending")
        from app.models.common import utc_now

        await db.ai_proposals.update_one(
            {"_id": doc["_id"]},
            {
                "$set": {
                    "status": "approved",
                    "reviewedBy": user["_id"],
                    "reviewedAt": utc_now(),
                    "reviewNote": "Approved from command center",
                }
            },
        )
        await log_audit(
            db,
            user=user,
            action="approve",
            resource="ai_proposal",
            resource_id=pid,
            client_id=str(doc.get("clientId")) if doc.get("clientId") else None,
            meta={"source": "command_center", "itemId": item_id},
        )
        return {"status": "approved", "proposalId": pid, "executeRequired": True}

    if payload.action == "draft_action" and payload.opportunity_id:
        from app.services.ai_proposals import create_proposal

        opp = await get_doc_or_404(db.client_opportunities, payload.opportunity_id)
        client_id = str(opp["clientId"])
        draft = opp.get("draftAction") or {}
        proposal = await create_proposal(
            db,
            client_id=client_id,
            kind=draft.get("kind") or "save_email_draft",
            label=draft.get("label") or opp.get("title", "Growth action"),
            payload={**(draft.get("payload") or {}), "opportunityId": payload.opportunity_id},
            user=user,
            source="opportunity",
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
            meta={"source": "command_center", "opportunityId": payload.opportunity_id},
        )
        return {"status": "drafted", "proposalId": pid, "approvalRequired": True}

    if payload.action == "dismiss":
        layout = await get_user_layout(db, user["_id"])
        if item_id not in layout.dismissed_ids:
            layout.dismissed_ids.append(item_id)
        await save_user_layout(db, user["_id"], layout)
        return {"status": "dismissed", "itemId": item_id}

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Use actionHref for open/draft_reply/reschedule — or approve/dismiss via this endpoint",
    )
