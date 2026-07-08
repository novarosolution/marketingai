"""Client portal API — read-only + approvals + messaging."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.portal_auth import ClientPortalUser
from app.models.common import PaginatedResponse, utc_now
from app.models.custom_dashboard import CustomDashboardRead
from app.models.invoice import InvoiceRead
from app.models.portal import PortalMessageCreate, PortalMessageRead
from app.models.social_post import ApprovalAction, SocialPostRead
from app.services import analytics as analytics_service
from app.services.report import build_report_html, html_to_pdf
from app.services.portal_branding import get_client_portal_settings
from app.utils.crud import build_paginated_response, get_doc_or_404, paginate, parse_object_id, serialize_doc

router = APIRouter(prefix="/portal", tags=["portal"])


def _client_id(user: dict) -> str:
    return str(user["clientId"])


async def _check_feature(db: AsyncIOMotorDatabase, client_id: str, feature: str) -> None:
    settings = await get_client_portal_settings(db, client_id)
    features = settings.get("features") or {}
    if not features.get(feature, True):
        raise HTTPException(status_code=403, detail=f"Feature '{feature}' is disabled")


@router.get("/branding")
async def portal_branding_for_user(
    user: ClientPortalUser,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    settings = await get_client_portal_settings(db, _client_id(user))
    branding = settings.get("branding") or {}
    client = await get_doc_or_404(db.clients, _client_id(user))
    return {
        "clientId": _client_id(user),
        "businessName": client.get("name", ""),
        "slug": settings.get("slug", ""),
        "brandName": branding.get("brandName") or client.get("name", ""),
        "logoUrl": branding.get("logoUrl", ""),
        "accentColor": branding.get("accentColor", "#2a6bff"),
        "secondaryColor": branding.get("secondaryColor", "#22d3ff"),
        "features": settings.get("features") or {},
    }


@router.get("/dashboard")
async def portal_dashboard(
    user: ClientPortalUser,
    range_key: str = Query("30d", alias="range"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    cid = _client_id(user)
    await _check_feature(db, cid, "dashboards")
    overview = await analytics_service.get_overview(db, cid, range_key)
    dashboards = await db.custom_dashboards.find(
        {"clientId": parse_object_id(cid), "visibleToClient": True}
    ).to_list(10)
    return {
        "overview": overview,
        "dashboards": [CustomDashboardRead.model_validate(serialize_doc(d)) for d in dashboards],
    }


@router.get("/reports/pdf")
async def portal_report_pdf(
    user: ClientPortalUser,
    range_key: str = Query("30d", alias="range"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Response:
    cid = _client_id(user)
    await _check_feature(db, cid, "reports")
    settings = await get_client_portal_settings(db, cid)
    branding = settings.get("branding") or {}
    client = await get_doc_or_404(db.clients, cid)
    white_label = {
        "brandName": branding.get("brandName") or client.get("name", ""),
        "logoUrl": branding.get("logoUrl", ""),
        "accentColor": branding.get("accentColor", "#2a6bff"),
    }
    html = await build_report_html(db, cid, range_key, white_label=white_label)
    pdf = html_to_pdf(html)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="report.pdf"'},
    )


@router.get("/approvals/posts", response_model=PaginatedResponse[SocialPostRead])
async def portal_pending_posts(
    user: ClientPortalUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100, alias="pageSize"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PaginatedResponse[SocialPostRead]:
    cid = _client_id(user)
    await _check_feature(db, cid, "approvals")
    query = {
        "clientId": parse_object_id(cid),
        "approval.status": "pending",
        "approval.reviewerType": "client",
    }
    docs, total = await paginate(
        db.social_posts, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, SocialPostRead)


@router.post("/approvals/posts/{post_id}/approve", response_model=SocialPostRead)
async def portal_approve_post(
    post_id: str,
    payload: ApprovalAction,
    user: ClientPortalUser,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SocialPostRead:
    cid = _client_id(user)
    post = await get_doc_or_404(db.social_posts, post_id)
    if str(post["clientId"]) != cid:
        raise HTTPException(status_code=404, detail="Post not found")
    if (post.get("approval") or {}).get("status") != "pending":
        raise HTTPException(status_code=400, detail="Post is not pending approval")

    new_status = "scheduled" if post.get("scheduledAt") else "draft"
    await db.social_posts.update_one(
        {"_id": parse_object_id(post_id)},
        {
            "$set": {
                "status": new_status,
                "approval.status": "approved",
                "approval.reviewedBy": str(user["_id"]),
                "approval.reviewedAt": utc_now(),
                "approval.reviewerType": "client",
                "approval.note": payload.note,
            }
        },
    )
    doc = await get_doc_or_404(db.social_posts, post_id)
    return SocialPostRead.model_validate(serialize_doc(doc))


@router.post("/approvals/posts/{post_id}/reject", response_model=SocialPostRead)
async def portal_reject_post(
    post_id: str,
    payload: ApprovalAction,
    user: ClientPortalUser,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> SocialPostRead:
    cid = _client_id(user)
    post = await get_doc_or_404(db.social_posts, post_id)
    if str(post["clientId"]) != cid:
        raise HTTPException(status_code=404, detail="Post not found")
    if (post.get("approval") or {}).get("status") != "pending":
        raise HTTPException(status_code=400, detail="Post is not pending approval")

    await db.social_posts.update_one(
        {"_id": parse_object_id(post_id)},
        {
            "$set": {
                "status": "draft",
                "approval.status": "rejected",
                "approval.reviewedBy": str(user["_id"]),
                "approval.reviewedAt": utc_now(),
                "approval.reviewerType": "client",
                "approval.note": payload.note,
            }
        },
    )
    doc = await get_doc_or_404(db.social_posts, post_id)
    return SocialPostRead.model_validate(serialize_doc(doc))


@router.get("/invoices", response_model=PaginatedResponse[InvoiceRead])
async def portal_invoices(
    user: ClientPortalUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100, alias="pageSize"),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PaginatedResponse[InvoiceRead]:
    cid = _client_id(user)
    await _check_feature(db, cid, "invoices")
    query = {
        "clientId": parse_object_id(cid),
        "status": {"$in": ["sent", "paid", "overdue"]},
    }
    docs, total = await paginate(
        db.invoices, query, page, page_size, sort=[("dueDate", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, InvoiceRead)


@router.get("/messages", response_model=list[PortalMessageRead])
async def portal_messages(
    user: ClientPortalUser,
    limit: int = Query(100, ge=1, le=200),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[PortalMessageRead]:
    cid = _client_id(user)
    await _check_feature(db, cid, "messaging")
    docs = (
        await db.portal_messages.find({"clientId": parse_object_id(cid)})
        .sort("createdAt", 1)
        .limit(limit)
        .to_list(limit)
    )
    return [PortalMessageRead.model_validate(serialize_doc(d)) for d in docs]


@router.post("/messages", response_model=PortalMessageRead, status_code=status.HTTP_201_CREATED)
async def portal_send_message(
    payload: PortalMessageCreate,
    user: ClientPortalUser,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PortalMessageRead:
    cid = _client_id(user)
    await _check_feature(db, cid, "messaging")
    doc = {
        "clientId": parse_object_id(cid),
        "senderType": "client",
        "senderName": user.get("name", "Client"),
        "senderId": user["_id"],
        "body": payload.body.strip(),
        "createdAt": utc_now(),
    }
    result = await db.portal_messages.insert_one(doc)
    created = await get_doc_or_404(db.portal_messages, str(result.inserted_id))
    return PortalMessageRead.model_validate(serialize_doc(created))
