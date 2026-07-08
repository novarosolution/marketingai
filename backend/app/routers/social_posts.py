"""Social posts CRUD, scheduling, approval."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.social_post import (
    ApprovalAction,
    SocialPostCreate,
    SocialPostRead,
    SocialPostUpdate,
)
from app.services.audit import log_audit
from app.services.social_publish import publish_post
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
    serialize_doc,
)

router = APIRouter(prefix="/social/posts", tags=["social-posts"])


def _to_read(db_doc: dict, account_names: list[str] | None = None) -> SocialPostRead:
    s = serialize_doc(db_doc)
    return SocialPostRead.model_validate({**s, "accountNames": account_names or []})


async def _enrich_post(db: AsyncIOMotorDatabase, doc: dict) -> SocialPostRead:
    names: list[str] = []
    for aid in doc.get("accountIds") or []:
        acc = await db.social_accounts.find_one(
            {"_id": parse_object_id(str(aid))}, {"displayName": 1}
        )
        if acc:
            names.append(acc.get("displayName", ""))
    return _to_read(doc, names)


@router.get("", response_model=PaginatedResponse[SocialPostRead])
async def list_posts(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    status_filter: str | None = Query(None, alias="status"),
    from_date: str | None = Query(None, alias="from"),
    to_date: str | None = Query(None, alias="to"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[SocialPostRead]:
    query: dict = {"clientId": parse_object_id(client_id, "clientId")}
    if status_filter:
        query["status"] = status_filter
    if from_date or to_date:
        sched: dict = {}
        if from_date:
            sched["$gte"] = datetime.fromisoformat(from_date.replace("Z", "+00:00"))
        if to_date:
            sched["$lte"] = datetime.fromisoformat(to_date.replace("Z", "+00:00"))
        query["scheduledAt"] = sched
    docs, total = await paginate(
        db.social_posts, query, page, page_size, sort=[("scheduledAt", 1), ("createdAt", -1)]
    )
    items = [await _enrich_post(db, d) for d in docs]
    pages = (total + page_size - 1) // page_size if page_size else 0
    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@router.get("/calendar", response_model=list[SocialPostRead])
async def calendar_posts(
    client_id: str = Query(..., alias="clientId"),
    from_date: str = Query(..., alias="from"),
    to_date: str = Query(..., alias="to"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> list[SocialPostRead]:
    query = {
        "clientId": parse_object_id(client_id, "clientId"),
        "scheduledAt": {
            "$gte": datetime.fromisoformat(from_date.replace("Z", "+00:00")),
            "$lte": datetime.fromisoformat(to_date.replace("Z", "+00:00")),
        },
    }
    docs = await db.social_posts.find(query).sort("scheduledAt", 1).to_list(500)
    return [await _enrich_post(db, d) for d in docs]


@router.post("", response_model=SocialPostRead, status_code=status.HTTP_201_CREATED)
async def create_post(
    payload: SocialPostCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SocialPostRead:
    doc = model_to_doc(payload)
    doc["accountIds"] = [
        parse_object_id(aid) for aid in (payload.account_ids or [])
    ]
    doc["createdAt"] = utc_now()
    doc.setdefault("stats", {})
    doc.setdefault("approval", {"status": "none"})
    doc.setdefault("externalIds", {})
    result = await db.social_posts.insert_one(doc)
    pid = str(result.inserted_id)
    await log_audit(
        db, user=user, action="create", resource="social_posts",
        resource_id=pid, client_id=payload.client_id,
    )
    return await _enrich_post(db, await get_doc_or_404(db.social_posts, pid))


@router.get("/{post_id}", response_model=SocialPostRead)
async def get_post(
    post_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> SocialPostRead:
    return await _enrich_post(db, await get_doc_or_404(db.social_posts, post_id))


@router.patch("/{post_id}", response_model=SocialPostRead)
async def update_post(
    post_id: str,
    payload: SocialPostUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SocialPostRead:
    await get_doc_or_404(db.social_posts, post_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if "accountIds" in updates and updates["accountIds"] is not None:
        updates["accountIds"] = [
            parse_object_id(aid) for aid in updates["accountIds"]
        ]
    if updates:
        await db.social_posts.update_one(
            {"_id": parse_object_id(post_id)}, {"$set": updates}
        )
    await log_audit(
        db, user=user, action="update", resource="social_posts", resource_id=post_id
    )
    return await _enrich_post(db, await get_doc_or_404(db.social_posts, post_id))


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(
    post_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    await get_doc_or_404(db.social_posts, post_id)
    await db.social_posts.delete_one({"_id": parse_object_id(post_id)})
    await log_audit(
        db, user=user, action="delete", resource="social_posts", resource_id=post_id
    )


@router.post("/{post_id}/submit-approval", response_model=SocialPostRead)
async def submit_for_approval(
    post_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SocialPostRead:
    await db.social_posts.update_one(
        {"_id": parse_object_id(post_id)},
        {"$set": {
            "status": "pending_approval",
            "approval.status": "pending",
            "approval.reviewerType": "client",
        }},
    )
    await log_audit(
        db, user=user, action="submit_approval", resource="social_posts", resource_id=post_id
    )
    return await _enrich_post(db, await get_doc_or_404(db.social_posts, post_id))


@router.post("/{post_id}/approve", response_model=SocialPostRead)
async def approve_post(
    post_id: str,
    payload: ApprovalAction,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SocialPostRead:
    post = await get_doc_or_404(db.social_posts, post_id)
    if (post.get("approval") or {}).get("reviewerType") == "client":
        raise HTTPException(
            status_code=400,
            detail="This post requires client portal approval",
        )
    new_status = "scheduled" if post.get("scheduledAt") else "draft"
    await db.social_posts.update_one(
        {"_id": parse_object_id(post_id)},
        {
            "$set": {
                "status": new_status,
                "approval.status": "approved",
                "approval.reviewedBy": str(user.get("_id", "")),
                "approval.reviewedAt": utc_now(),
                "approval.note": payload.note,
            }
        },
    )
    await log_audit(
        db, user=user, action="approve", resource="social_posts", resource_id=post_id
    )
    return await _enrich_post(db, await get_doc_or_404(db.social_posts, post_id))


@router.post("/{post_id}/reject", response_model=SocialPostRead)
async def reject_post(
    post_id: str,
    payload: ApprovalAction,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SocialPostRead:
    post = await get_doc_or_404(db.social_posts, post_id)
    if (post.get("approval") or {}).get("reviewerType") == "client":
        raise HTTPException(
            status_code=400,
            detail="This post requires client portal approval",
        )
    await db.social_posts.update_one(
        {"_id": parse_object_id(post_id)},
        {
            "$set": {
                "status": "draft",
                "approval.status": "rejected",
                "approval.reviewedBy": str(user.get("_id", "")),
                "approval.reviewedAt": utc_now(),
                "approval.note": payload.note,
            }
        },
    )
    await log_audit(
        db, user=user, action="reject", resource="social_posts", resource_id=post_id
    )
    return await _enrich_post(db, await get_doc_or_404(db.social_posts, post_id))


@router.post("/{post_id}/schedule", response_model=SocialPostRead)
async def schedule_post(
    post_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SocialPostRead:
    post = await get_doc_or_404(db.social_posts, post_id)
    if not post.get("scheduledAt"):
        raise HTTPException(status_code=400, detail="Set scheduledAt before scheduling")
    approval = (post.get("approval") or {}).get("status", "none")
    if approval == "pending":
        raise HTTPException(status_code=400, detail="Awaiting approval")
    if approval == "rejected":
        raise HTTPException(status_code=400, detail="Post was rejected")
    await db.social_posts.update_one(
        {"_id": parse_object_id(post_id)},
        {"$set": {"status": "scheduled"}},
    )
    await log_audit(
        db, user=user, action="schedule", resource="social_posts", resource_id=post_id
    )
    return await _enrich_post(db, await get_doc_or_404(db.social_posts, post_id))


@router.post("/{post_id}/publish")
async def publish_now(
    post_id: str,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    try:
        result = await publish_post(db, post_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await log_audit(
        db, user=user, action="publish", resource="social_posts", resource_id=post_id
    )
    return result
