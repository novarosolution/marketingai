"""CRM deals API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.deal import (
    DealCreate,
    DealInvoiceHandoff,
    DealRead,
    DealStats,
    DealStatus,
    DealUpdate,
    RottingDeal,
)
from app.services.audit import log_audit
from app.services.client_access import assert_client_in_team
from app.services.deal_pipeline import (
    create_invoice_from_won_deal,
    find_rotting_deals,
    rotting_reason,
    run_stage_automations,
    stage_probability,
    validate_lost_reason,
    weighted_forecast,
    days_stale,
    DEFAULT_ROTTING_DAYS,
)
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/deals", tags=["deals"])


async def _assert_deal_access(db: AsyncIOMotorDatabase, user: dict, deal: dict) -> None:
    await assert_client_in_team(db, user, str(deal["clientId"]))


async def _enrich_deals(
    db: AsyncIOMotorDatabase,
    docs: list[dict],
    *,
    rotting_days: int = DEFAULT_ROTTING_DAYS,
) -> list[dict]:
    contact_ids = {d["contactId"] for d in docs if d.get("contactId")}
    names: dict[str, str] = {}
    if contact_ids:
        async for c in db.contacts.find({"_id": {"$in": list(contact_ids)}}):
            names[str(c["_id"])] = c.get("name", "")

    now = utc_now()
    for d in docs:
        cid = d.get("contactId")
        d["contactName"] = names.get(str(cid), "") if cid else None
        d["daysStale"] = days_stale(d, now=now)
        d["isRotting"] = rotting_reason(d, rotting_days=rotting_days, now=now) is not None
    return docs


async def _pipeline_rotting_days(db: AsyncIOMotorDatabase, pipeline_id: str | None) -> int:
    if not pipeline_id:
        return DEFAULT_ROTTING_DAYS
    pipeline = await db.pipelines.find_one({"_id": parse_object_id(pipeline_id)})
    return (pipeline or {}).get("rottingDays") or DEFAULT_ROTTING_DAYS


@router.get("/stats", response_model=DealStats)
async def deal_stats(
    client_id: str = Query(..., alias="clientId"),
    pipeline_id: str | None = Query(None, alias="pipelineId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> DealStats:
    await assert_client_in_team(db, user, client_id)
    query: dict = {"clientId": parse_object_id(client_id, "clientId")}
    if pipeline_id:
        query["pipelineId"] = parse_object_id(pipeline_id, "pipelineId")

    open_deals = await db.deals.find({**query, "status": "open"}).to_list(500)
    won = await db.deals.count_documents({**query, "status": "won"})
    lost = await db.deals.count_documents({**query, "status": "lost"})

    pipeline_value = sum(d.get("value", 0) for d in open_deals)
    forecast = weighted_forecast(open_deals)
    closed = won + lost
    win_rate = (won / closed * 100) if closed else 0.0
    rotting = await find_rotting_deals(
        db, client_id=client_id, pipeline_id=pipeline_id
    )

    return DealStats(
        clientId=client_id,
        pipelineId=pipeline_id,
        pipelineValue=pipeline_value,
        forecast=forecast,
        weightedForecast=forecast,
        winRate=round(win_rate, 1),
        openCount=len(open_deals),
        wonCount=won,
        lostCount=lost,
        rottingCount=len(rotting),
    )


@router.get("/rotting", response_model=list[RottingDeal])
async def list_rotting_deals(
    client_id: str = Query(..., alias="clientId"),
    pipeline_id: str | None = Query(None, alias="pipelineId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> list[RottingDeal]:
    await assert_client_in_team(db, user, client_id)
    rows = await find_rotting_deals(db, client_id=client_id, pipeline_id=pipeline_id)
    return [RottingDeal.model_validate(r) for r in rows]


@router.get("", response_model=PaginatedResponse[DealRead])
async def list_deals(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    pipeline_id: str | None = Query(None, alias="pipelineId"),
    status_filter: DealStatus | None = Query(None, alias="status"),
    stage: str | None = None,
    q: str | None = Query(None, description="Search deal title"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> PaginatedResponse[DealRead]:
    if not client_id:
        raise HTTPException(status_code=400, detail="clientId is required")
    await assert_client_in_team(db, user, client_id)

    query: dict = {"clientId": parse_object_id(client_id, "clientId")}
    if pipeline_id:
        query["pipelineId"] = parse_object_id(pipeline_id, "pipelineId")
    if status_filter:
        query["status"] = status_filter
    if stage:
        query["stage"] = stage
    if q and q.strip():
        query["title"] = {"$regex": q.strip(), "$options": "i"}

    docs, total = await paginate(
        db.deals, query, page, page_size, sort=[("value", -1), ("createdAt", -1)]
    )
    rotting_days = await _pipeline_rotting_days(db, pipeline_id)
    docs = await _enrich_deals(db, docs, rotting_days=rotting_days)
    return build_paginated_response(docs, total, page, page_size, DealRead)


@router.post("", response_model=DealRead, status_code=status.HTTP_201_CREATED)
async def create_deal(
    payload: DealCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DealRead:
    await assert_client_in_team(db, user, payload.client_id)
    pipeline = await get_doc_or_404(db.pipelines, payload.pipeline_id)
    if str(pipeline.get("clientId")) != str(parse_object_id(payload.client_id)):
        raise HTTPException(status_code=400, detail="Pipeline does not belong to client")

    doc = model_to_doc(payload)
    if payload.contact_id:
        contact = await get_doc_or_404(db.contacts, payload.contact_id)
        if str(contact.get("clientId")) != str(doc["clientId"]):
            raise HTTPException(status_code=400, detail="Contact does not belong to client")

    stages = pipeline.get("stages", [])
    if not doc.get("probability") and doc.get("stage") in stages:
        doc["probability"] = stage_probability(stages, doc["stage"])
    now = utc_now()
    doc["createdAt"] = now
    doc["stageChangedAt"] = now
    result = await db.deals.insert_one(doc)
    did = str(result.inserted_id)
    await log_audit(
        db,
        user=user,
        action="create",
        resource="deals",
        resource_id=did,
        client_id=payload.client_id,
    )
    created = await get_doc_or_404(db.deals, did)
    rotting_days = pipeline.get("rottingDays") or DEFAULT_ROTTING_DAYS
    enriched = (await _enrich_deals(db, [created], rotting_days=rotting_days))[0]
    return DealRead.model_validate(enriched)


@router.get("/{deal_id}", response_model=DealRead)
async def get_deal(
    deal_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DealRead:
    doc = await get_doc_or_404(db.deals, deal_id)
    await _assert_deal_access(db, user, doc)
    pipeline_id = str(doc.get("pipelineId", ""))
    rotting_days = await _pipeline_rotting_days(db, pipeline_id or None)
    enriched = (await _enrich_deals(db, [doc], rotting_days=rotting_days))[0]
    return DealRead.model_validate(enriched)


@router.patch("/{deal_id}", response_model=DealRead)
async def update_deal(
    deal_id: str,
    payload: DealUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DealRead:
    existing = await get_doc_or_404(db.deals, deal_id)
    await _assert_deal_access(db, user, existing)

    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        rotting_days = await _pipeline_rotting_days(db, str(existing.get("pipelineId", "")))
        enriched = (await _enrich_deals(db, [existing], rotting_days=rotting_days))[0]
        return DealRead.model_validate(enriched)

    merged = {**existing, **updates}
    validate_lost_reason(updates, existing)

    now = utc_now()
    pipeline_id = updates.get("pipelineId") or existing.get("pipelineId")
    pipeline = await db.pipelines.find_one({"_id": pipeline_id})

    if "stage" in updates and updates["stage"] != existing.get("stage"):
        updates["stageChangedAt"] = now
        if pipeline and "probability" not in updates:
            updates["probability"] = stage_probability(
                pipeline.get("stages", []), updates["stage"]
            )

    if updates.get("status") == "won" and existing.get("status") != "won":
        updates.setdefault("probability", 100)
        updates["wonAt"] = now
    elif updates.get("status") == "lost" and existing.get("status") != "lost":
        updates.setdefault("probability", 0)
        updates["lostAt"] = now

    if "contactId" in updates and updates["contactId"]:
        contact = await get_doc_or_404(db.contacts, str(updates["contactId"]))
        if str(contact.get("clientId")) != str(existing.get("clientId")):
            raise HTTPException(status_code=400, detail="Contact does not belong to client")

    await db.deals.update_one({"_id": parse_object_id(deal_id)}, {"$set": updates})
    doc = await get_doc_or_404(db.deals, deal_id)

    automation_ran: list[str] = []
    if pipeline and "stage" in updates and updates["stage"] != existing.get("stage"):
        automation_ran = await run_stage_automations(
            db, pipeline=pipeline, deal=doc, user=user
        )

    if updates.get("status") == "won" and existing.get("status") != "won":
        contact_id = updates.get("contactId") or existing.get("contactId")
        if contact_id:
            try:
                from app.services.review_requests import send_review_request

                await send_review_request(
                    db,
                    client_id=str(existing["clientId"]),
                    contact_id=str(contact_id),
                    channels=["whatsapp", "email"],
                    trigger="purchase",
                )
            except Exception:
                pass

    await log_audit(
        db,
        user=user,
        action="update",
        resource="deals",
        resource_id=deal_id,
        client_id=str(existing.get("clientId", "")),
        meta={"fields": list(updates.keys()), "automations": automation_ran},
    )
    rotting_days = (pipeline or {}).get("rottingDays") or DEFAULT_ROTTING_DAYS
    enriched = (await _enrich_deals(db, [doc], rotting_days=rotting_days))[0]
    return DealRead.model_validate(enriched)


@router.post("/{deal_id}/create-invoice", response_model=DealInvoiceHandoff)
async def create_invoice_from_deal(
    deal_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DealInvoiceHandoff:
    existing = await get_doc_or_404(db.deals, deal_id)
    await _assert_deal_access(db, user, existing)

    invoice = await create_invoice_from_won_deal(db, deal_id, user=user)
    await log_audit(
        db,
        user=user,
        action="create",
        resource="invoices",
        resource_id=str(invoice["_id"]),
        client_id=str(existing.get("clientId", "")),
        meta={"fromDealId": deal_id},
    )
    return DealInvoiceHandoff(
        invoiceId=str(invoice["_id"]),
        invoiceNumber=invoice.get("invoiceNumber", ""),
        amount=invoice.get("amount", 0),
        dealId=deal_id,
    )


@router.delete("/{deal_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_deal(
    deal_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.deals, deal_id)
    await _assert_deal_access(db, user, existing)
    result = await db.deals.delete_one({"_id": parse_object_id(deal_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Deal not found")
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="deals",
        resource_id=deal_id,
        client_id=str(existing.get("clientId", "")),
    )
