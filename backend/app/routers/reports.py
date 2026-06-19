"""PDF reports, shareable links, and scheduled delivery."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.analytics import RangeKey
from app.models.common import PaginatedResponse, utc_now
from app.models.scheduled_report import (
    ReportShareCreate,
    ReportShareRead,
    ScheduledReportCreate,
    ScheduledReportRead,
    ScheduledReportUpdate,
)
from app.services.report import build_report_html, html_to_pdf
from app.services.scheduled_reports import create_report_share, ensure_next_run
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/{client_id}/pdf")
async def download_client_report(
    client_id: str,
    range: RangeKey = Query("30d"),
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Response:
    client = await get_doc_or_404(db.clients, client_id)
    try:
        html = await build_report_html(db, client_id, range)
        pdf_bytes = html_to_pdf(html)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Failed to generate report") from exc

    safe_name = client["name"].replace(" ", "-").lower()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="novaro-report-{safe_name}.pdf"'},
    )


@router.post("/share", response_model=ReportShareRead)
async def create_share_link(
    payload: ReportShareCreate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ReportShareRead:
    doc = await create_report_share(
        db,
        client_id=payload.client_id,
        range_key=payload.range,
        expires_days=payload.expires_days,
        white_label=model_to_doc(payload.white_label) if payload.white_label else {},
    )
    base = settings.frontend_origin.rstrip("/")
    return ReportShareRead.model_validate(
        {**doc, "url": f"{base}/r/{doc['token']}"}
    )


@router.get("/schedules", response_model=PaginatedResponse[ScheduledReportRead])
async def list_scheduled_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[ScheduledReportRead]:
    query = {"clientId": parse_object_id(client_id)}
    docs, total = await paginate(
        db.scheduled_reports, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(docs, total, page, page_size, ScheduledReportRead)


@router.post("/schedules", response_model=ScheduledReportRead)
async def create_scheduled_report(
    payload: ScheduledReportCreate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ScheduledReportRead:
    now = utc_now()
    doc = model_to_doc(payload)
    doc["createdAt"] = now
    doc["lastSentAt"] = None
    doc["nextRunAt"] = None
    result = await db.scheduled_reports.insert_one(doc)
    created = await get_doc_or_404(db.scheduled_reports, str(result.inserted_id))
    await ensure_next_run(db, created)
    created = await get_doc_or_404(db.scheduled_reports, str(result.inserted_id))
    return ScheduledReportRead.model_validate(created)


@router.patch("/schedules/{schedule_id}", response_model=ScheduledReportRead)
async def update_scheduled_report(
    schedule_id: str,
    payload: ScheduledReportUpdate,
    _user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ScheduledReportRead:
    updates = model_to_doc(payload, exclude_unset=True)
    if updates:
        await db.scheduled_reports.update_one(
            {"_id": parse_object_id(schedule_id)},
            {"$set": updates},
        )
    doc = await get_doc_or_404(db.scheduled_reports, schedule_id)
    if doc.get("enabled") and not doc.get("nextRunAt"):
        await ensure_next_run(db, doc)
        doc = await get_doc_or_404(db.scheduled_reports, schedule_id)
    return ScheduledReportRead.model_validate(doc)


@router.delete("/schedules/{schedule_id}", status_code=204)
async def delete_scheduled_report(
    schedule_id: str,
    _user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    result = await db.scheduled_reports.delete_one({"_id": parse_object_id(schedule_id)})
    if result.deleted_count == 0:
        await get_doc_or_404(db.scheduled_reports, schedule_id)
