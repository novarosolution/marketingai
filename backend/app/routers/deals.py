"""CRM deals API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.deal import DealCreate, DealRead, DealStats, DealStatus, DealUpdate
from app.services.audit import log_audit
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/deals", tags=["deals"])

STAGE_PROBABILITIES = [20, 40, 60, 80, 95]


def _stage_probability(stages: list[str], stage: str) -> int:
    if stage not in stages:
        return 10
    idx = stages.index(stage)
    if idx < len(STAGE_PROBABILITIES):
        return STAGE_PROBABILITIES[idx]
    return min(95, 10 + idx * 15)


async def _enrich_deals(db: AsyncIOMotorDatabase, docs: list[dict]) -> list[dict]:
    contact_ids = {d["contactId"] for d in docs if d.get("contactId")}
    names: dict[str, str] = {}
    if contact_ids:
        async for c in db.contacts.find({"_id": {"$in": list(contact_ids)}}):
            names[str(c["_id"])] = c.get("name", "")
    for d in docs:
        cid = d.get("contactId")
        d["contactName"] = names.get(str(cid), "") if cid else None
    return docs


@router.get("/stats", response_model=DealStats)
async def deal_stats(
    client_id: str = Query(..., alias="clientId"),
    pipeline_id: str | None = Query(None, alias="pipelineId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> DealStats:
    query: dict = {"clientId": parse_object_id(client_id, "clientId")}
    if pipeline_id:
        query["pipelineId"] = parse_object_id(pipeline_id, "pipelineId")

    open_deals = await db.deals.find({**query, "status": "open"}).to_list(500)
    won = await db.deals.count_documents({**query, "status": "won"})
    lost = await db.deals.count_documents({**query, "status": "lost"})

    pipeline_value = sum(d.get("value", 0) for d in open_deals)
    forecast = sum(
        d.get("value", 0) * d.get("probability", 0) / 100 for d in open_deals
    )
    closed = won + lost
    win_rate = (won / closed * 100) if closed else 0.0

    return DealStats(
        clientId=client_id,
        pipelineId=pipeline_id,
        pipelineValue=pipeline_value,
        forecast=forecast,
        winRate=round(win_rate, 1),
        openCount=len(open_deals),
        wonCount=won,
        lostCount=lost,
    )


@router.get("", response_model=PaginatedResponse[DealRead])
async def list_deals(
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    pipeline_id: str | None = Query(None, alias="pipelineId"),
    status_filter: DealStatus | None = Query(None, alias="status"),
    stage: str | None = None,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[DealRead]:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    if pipeline_id:
        query["pipelineId"] = parse_object_id(pipeline_id, "pipelineId")
    if status_filter:
        query["status"] = status_filter
    if stage:
        query["stage"] = stage

    docs, total = await paginate(
        db.deals, query, page, page_size, sort=[("value", -1), ("createdAt", -1)]
    )
    docs = await _enrich_deals(db, docs)
    return build_paginated_response(docs, total, page, page_size, DealRead)


@router.post("", response_model=DealRead, status_code=status.HTTP_201_CREATED)
async def create_deal(
    payload: DealCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DealRead:
    pipeline = await get_doc_or_404(db.pipelines, payload.pipeline_id)
    doc = model_to_doc(payload)
    if payload.contact_id:
        await get_doc_or_404(db.contacts, payload.contact_id)
    stages = pipeline.get("stages", [])
    if not doc.get("probability") and doc.get("stage") in stages:
        doc["probability"] = _stage_probability(stages, doc["stage"])
    doc["createdAt"] = utc_now()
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
    enriched = (await _enrich_deals(db, [created]))[0]
    return DealRead.model_validate(enriched)


@router.get("/{deal_id}", response_model=DealRead)
async def get_deal(
    deal_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DealRead:
    doc = await get_doc_or_404(db.deals, deal_id)
    enriched = (await _enrich_deals(db, [doc]))[0]
    return DealRead.model_validate(enriched)


@router.patch("/{deal_id}", response_model=DealRead)
async def update_deal(
    deal_id: str,
    payload: DealUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DealRead:
    existing = await get_doc_or_404(db.deals, deal_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        enriched = (await _enrich_deals(db, [existing]))[0]
        return DealRead.model_validate(enriched)

    if "stage" in updates and "probability" not in updates:
        pipeline_id = updates.get("pipelineId") or existing.get("pipelineId")
        pipeline = await db.pipelines.find_one({"_id": pipeline_id})
        if pipeline:
            updates["probability"] = _stage_probability(
                pipeline.get("stages", []), updates["stage"]
            )

    if updates.get("status") == "won":
        updates.setdefault("probability", 100)
    elif updates.get("status") == "lost":
        updates.setdefault("probability", 0)

    if "contactId" in updates and updates["contactId"]:
        await get_doc_or_404(db.contacts, str(updates["contactId"]))

    await db.deals.update_one({"_id": parse_object_id(deal_id)}, {"$set": updates})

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
        meta={"fields": list(updates.keys())},
    )
    doc = await get_doc_or_404(db.deals, deal_id)
    enriched = (await _enrich_deals(db, [doc]))[0]
    return DealRead.model_validate(enriched)


@router.delete("/{deal_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_deal(
    deal_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.deals, deal_id)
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
