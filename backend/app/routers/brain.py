"""Novaro Brain admin API — knowledge curation, feedback, stats, export."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import PlainTextResponse
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import Field

from app.db import get_db
from app.dependencies.auth import require_role
from app.models.brain import (
    BrainAnalyticsResponse,
    BrainBulkActionRequest,
    BrainCreateKnowledgeRequest,
    BrainDashboardStats,
    BrainDocumentRead,
    BrainDocumentScopeUpdate,
    BrainEditEntryRequest,
    BrainFeedbackRequest,
    BrainImportRequest,
    BrainKnowledgeUpdate,
    BrainMergeRequest,
    BrainSettings,
    BrainSettingsUpdate,
    BrainStats,
)
from app.models.common import MongoModel
from app.services.audit import log_audit
from app.services.brain.analytics import brain_analytics, export_analytics_csv
from app.services.brain.admin import (
    bulk_action,
    dashboard_stats,
    edit_entry,
    find_conflicts,
    get_brain_settings,
    get_entry_detail,
    import_text_knowledge,
    merge_entries,
    query_knowledge,
    refresh_web_entry,
    update_brain_settings,
)
from app.services.brain.interactions import apply_feedback, brain_stats, acceptance_rates, resolve_interaction_id
from app.services.brain.ingestion import (
    delete_document,
    ingest_document_bytes,
    ingest_pasted_text,
    list_documents,
    reindex_document,
    update_document_scope,
)
from app.services.brain.knowledge import delete_knowledge, seed_marketing_knowledge, store_knowledge
from app.services.brain.search import search_brain
from app.utils.crud import get_doc_or_404, parse_object_id

router = APIRouter(prefix="/brain", tags=["brain"])


@router.get("/stats", response_model=BrainStats)
async def get_brain_stats(
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BrainStats:
    raw = await brain_stats(db, user["teamId"])
    return BrainStats.model_validate(raw)


@router.get("/analytics", response_model=BrainAnalyticsResponse)
async def get_brain_analytics(
    range: Literal["7d", "30d", "90d", "6m"] = Query("30d"),
    client_id: str | None = Query(None, alias="clientId"),
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BrainAnalyticsResponse:
    raw = await brain_analytics(db, user["teamId"], range_key=range, client_id=client_id)
    return BrainAnalyticsResponse.model_validate(raw)


@router.get("/analytics/export")
async def export_brain_analytics(
    range: Literal["7d", "30d", "90d", "6m"] = Query("30d"),
    client_id: str | None = Query(None, alias="clientId"),
    format: Literal["csv", "json"] = Query("csv"),
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PlainTextResponse:
    raw = await brain_analytics(db, user["teamId"], range_key=range, client_id=client_id)
    await log_audit(
        db,
        user=user,
        action="export",
        resource="brain_analytics",
        meta={"range": range, "clientId": client_id, "format": format},
    )
    if format == "json":
        body = json.dumps(raw, ensure_ascii=False, indent=2, default=str)
        return PlainTextResponse(
            content=body,
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=novaro-brain-analytics.json"},
        )
    csv_body = export_analytics_csv(raw)
    return PlainTextResponse(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=novaro-brain-analytics.csv"},
    )


@router.get("/dashboard", response_model=BrainDashboardStats)
async def get_brain_dashboard(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BrainDashboardStats:
    raw = await dashboard_stats(db, user["teamId"])
    return BrainDashboardStats.model_validate(raw)


@router.get("/settings", response_model=BrainSettings)
async def read_brain_settings(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BrainSettings:
    return BrainSettings.model_validate(await get_brain_settings(db, user["teamId"]))


@router.put("/settings", response_model=BrainSettings)
async def write_brain_settings(
    payload: BrainSettingsUpdate,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BrainSettings:
    data = await update_brain_settings(
        db, user["teamId"], payload.model_dump(by_alias=True, exclude_unset=True)
    )
    await log_audit(db, user=user, action="update", resource="brain_settings")
    return BrainSettings.model_validate(data)


@router.get("/knowledge")
async def brain_knowledge_list(
    q: str | None = None,
    search_mode: Literal["keyword", "semantic"] = Query("keyword", alias="searchMode"),
    kind: str | None = None,
    client_id: str | None = Query(None, alias="clientId"),
    quality: str | None = None,
    provider: str | None = None,
    needs_review: bool = Query(False, alias="needsReview"),
    date_from: datetime | None = Query(None, alias="dateFrom"),
    date_to: datetime | None = Query(None, alias="dateTo"),
    min_reuse: int = Query(0, ge=0, alias="minReuse"),
    sort: str = Query("-recency"),
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100, alias="pageSize"),
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    return await query_knowledge(
        db,
        team_id=user["teamId"],
        q=q,
        search_mode=search_mode,
        kind=kind,
        client_id=client_id,
        quality=quality,
        provider=provider,
        needs_review=needs_review,
        date_from=date_from,
        date_to=date_to,
        min_reuse=min_reuse,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/knowledge/{entry_id}")
async def brain_knowledge_detail(
    entry_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    detail = await get_entry_detail(db, team_id=user["teamId"], entry_id=entry_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Knowledge entry not found")
    return detail


@router.post("/knowledge/seed")
async def seed_knowledge(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, int]:
    added = await seed_marketing_knowledge(db, user["teamId"])
    await log_audit(db, user=user, action="create", resource="brain_knowledge", meta={"seeded": added})
    return {"added": added}


@router.post("/knowledge")
async def create_knowledge(
    payload: BrainCreateKnowledgeRequest,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, str]:
    kid = await store_knowledge(
        db,
        team_id=user["teamId"],
        question=payload.question,
        answer=payload.answer,
        kind=payload.kind,
        task_type=payload.task_type,
        client_id=payload.client_id if payload.client_id != "global" else None,
        quality="accepted",
        verified=True,
        manual=True,
        tags=payload.tags,
    )
    await log_audit(db, user=user, action="create", resource="brain_knowledge", resource_id=kid)
    return {"id": kid}


@router.patch("/knowledge/{entry_id}")
async def update_knowledge_entry(
    entry_id: str,
    payload: BrainKnowledgeUpdate,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    entry = await get_doc_or_404(db.brain_knowledge, entry_id)
    if str(entry.get("teamId")) != str(user["teamId"]):
        raise HTTPException(status_code=403, detail="Not your team knowledge")

    if payload.answer is not None:
        detail = await edit_entry(
            db,
            team_id=user["teamId"],
            entry_id=entry_id,
            user_id=user.get("_id"),
            answer=payload.answer,
            quality=payload.quality,
        )
    else:
        detail = await edit_entry(
            db,
            team_id=user["teamId"],
            entry_id=entry_id,
            user_id=user.get("_id"),
            verified=payload.verified,
            pinned=payload.pinned,
            exclude_from_auto=payload.exclude_from_auto,
            quality=payload.quality,
        )
        if payload.status is not None:
            from app.models.common import utc_now

            await db.brain_knowledge.update_one(
                {"_id": parse_object_id(entry_id)},
                {"$set": {"status": payload.status, "updatedAt": utc_now()}},
            )
            detail = await get_entry_detail(db, team_id=user["teamId"], entry_id=entry_id)

    await log_audit(db, user=user, action="update", resource="brain_knowledge", resource_id=entry_id)
    return detail


@router.put("/knowledge/{entry_id}")
async def edit_knowledge_entry(
    entry_id: str,
    payload: BrainEditEntryRequest,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    entry = await get_doc_or_404(db.brain_knowledge, entry_id)
    if str(entry.get("teamId")) != str(user["teamId"]):
        raise HTTPException(status_code=403, detail="Not your team knowledge")
    detail = await edit_entry(
        db,
        team_id=user["teamId"],
        entry_id=entry_id,
        user_id=user.get("_id"),
        answer=payload.answer,
        question=payload.question,
        verified=payload.verified,
        pinned=payload.pinned,
        exclude_from_auto=payload.exclude_from_auto,
        note=payload.note or "",
    )
    await log_audit(db, user=user, action="update", resource="brain_knowledge", resource_id=entry_id)
    return detail


@router.post("/knowledge/{entry_id}/reject")
async def reject_knowledge_entry(
    entry_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, bool]:
    entry = await get_doc_or_404(db.brain_knowledge, entry_id)
    if str(entry.get("teamId")) != str(user["teamId"]):
        raise HTTPException(status_code=403, detail="Not your team knowledge")
    from app.models.common import utc_now

    await db.brain_knowledge.update_one(
        {"_id": parse_object_id(entry_id)},
        {"$set": {"quality": "rejected", "status": "deleted", "updatedAt": utc_now()}},
    )
    await log_audit(db, user=user, action="update", resource="brain_knowledge", resource_id=entry_id, meta={"reject": True})
    return {"ok": True}


@router.post("/knowledge/{entry_id}/refresh")
async def refresh_knowledge_web(
    entry_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    detail = await refresh_web_entry(db, team_id=user["teamId"], entry_id=entry_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Web entry not found")
    await log_audit(db, user=user, action="update", resource="brain_knowledge", resource_id=entry_id, meta={"refresh": True})
    return detail


@router.delete("/knowledge/{entry_id}")
async def remove_knowledge(
    entry_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, bool]:
    entry = await get_doc_or_404(db.brain_knowledge, entry_id)
    if str(entry.get("teamId")) != str(user["teamId"]):
        raise HTTPException(status_code=403, detail="Not your team knowledge")
    await delete_knowledge(db, entry_id)
    await log_audit(db, user=user, action="delete", resource="brain_knowledge", resource_id=entry_id)
    return {"ok": True}


@router.post("/knowledge/bulk")
async def bulk_knowledge_action(
    payload: BrainBulkActionRequest,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, int]:
    result = await bulk_action(
        db,
        team_id=user["teamId"],
        entry_ids=payload.entry_ids,
        action=payload.action,
        user_id=user.get("_id"),
        client_id=payload.client_id,
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="brain_knowledge",
        meta={"bulk": payload.action, "count": result["updated"]},
    )
    return result


@router.get("/conflicts")
async def brain_conflicts(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    items = await find_conflicts(db, team_id=user["teamId"])
    return {"items": items}


@router.post("/conflicts/merge")
async def brain_merge(
    payload: BrainMergeRequest,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    detail = await merge_entries(
        db,
        team_id=user["teamId"],
        keep_id=payload.keep_id,
        merge_id=payload.merge_id,
        user_id=user.get("_id"),
    )
    if not detail:
        raise HTTPException(status_code=404, detail="Entries not found")
    await log_audit(
        db,
        user=user,
        action="update",
        resource="brain_knowledge",
        resource_id=payload.keep_id,
        meta={"merged": payload.merge_id},
    )
    return detail


@router.post("/import")
async def import_knowledge(
    payload: BrainImportRequest,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    result = await ingest_pasted_text(
        db,
        team_id=user["teamId"],
        text=payload.text,
        title=payload.title,
        client_id=payload.client_id,
        scope=payload.scope,
        document_date=payload.document_date,
    )
    await log_audit(
        db,
        user=user,
        action="create",
        resource="brain_document",
        resource_id=result.get("documentId", ""),
        meta={"chunks": result.get("chunkCount"), "deduplicated": result.get("deduplicated")},
    )
    return result


@router.get("/documents")
async def brain_documents_list(
    client_id: str | None = Query(None, alias="clientId"),
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    items = await list_documents(db, team_id=user["teamId"], client_id=client_id)
    return {"items": items}


@router.post("/documents/ingest")
async def brain_document_ingest(
    file: UploadFile = File(...),
    client_id: str | None = Form(None),
    scope: Literal["global", "client"] = Form("global"),
    document_date: str | None = Form(None),
    force: bool = Form(False),
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    content = await file.read()
    result = await ingest_document_bytes(
        db,
        team_id=user["teamId"],
        filename=file.filename or "upload.bin",
        content=content,
        mime_type=file.content_type or "",
        client_id=client_id,
        scope=scope,
        document_date=document_date,
        force=force,
    )
    await log_audit(
        db,
        user=user,
        action="create",
        resource="brain_document",
        resource_id=result.get("documentId", ""),
        client_id=client_id,
        meta=result,
    )
    return result


@router.post("/documents/{document_id}/reindex")
async def brain_document_reindex(
    document_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    result = await reindex_document(db, team_id=user["teamId"], document_id=document_id)
    await log_audit(
        db,
        user=user,
        action="update",
        resource="brain_document",
        resource_id=document_id,
        meta={"reindex": True},
    )
    return result


@router.delete("/documents/{document_id}", status_code=204)
async def brain_document_delete(
    document_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    await delete_document(db, team_id=user["teamId"], document_id=document_id)
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="brain_document",
        resource_id=document_id,
    )


@router.patch("/documents/{document_id}/scope")
async def brain_document_scope(
    document_id: str,
    payload: BrainDocumentScopeUpdate,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    result = await update_document_scope(
        db,
        team_id=user["teamId"],
        document_id=document_id,
        scope=payload.scope,
        client_id=payload.client_id,
        exclude_from_rag=payload.exclude_from_rag,
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="brain_document",
        resource_id=document_id,
        meta=payload.model_dump(by_alias=True, exclude_unset=True),
    )
    return result


@router.get("/acceptance-rates")
async def get_acceptance_rates(
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    items = await acceptance_rates(db, user["teamId"])
    return {"items": items}


@router.post("/feedback")
async def brain_feedback(
    payload: BrainFeedbackRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    interaction_id = await resolve_interaction_id(
        db,
        team_id=user["teamId"],
        interaction_id=payload.interaction_id,
        prompt=payload.prompt,
        response=payload.response,
        feature=payload.feature,
        client_id=payload.client_id,
        provider=payload.provider,
        model=payload.model,
        mode=payload.mode,
        knowledge_id=payload.knowledge_id,
        user_id=user.get("_id"),
    )
    if not interaction_id:
        raise HTTPException(status_code=400, detail="interactionId or prompt/response/feature required")

    if payload.interaction_id:
        interaction = await get_doc_or_404(db.brain_interactions, interaction_id)
        if str(interaction.get("teamId")) != str(user["teamId"]):
            raise HTTPException(status_code=403, detail="Not your interaction")
    else:
        interaction = await db.brain_interactions.find_one({"_id": parse_object_id(interaction_id)})

    result = await apply_feedback(
        db,
        interaction_id=interaction_id,
        action=payload.action,
        edited_response=payload.edited_response,
        reject_reason=payload.reject_reason,
        star_rating=payload.star_rating,
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="brain_interaction",
        resource_id=interaction_id,
        meta={"action": payload.action, "reason": payload.reject_reason, "stars": payload.star_rating},
    )
    return result


@router.get("/search")
async def brain_search(
    q: str = Query(..., min_length=3),
    client_id: str | None = Query(None, alias="clientId"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, Any]:
    matches = await search_brain(
        db, team_id=user["teamId"], query=q, client_id=client_id, limit=8
    )
    return {
        "items": [
            {
                "entryId": m.entry_id,
                "question": m.question,
                "answer": m.answer[:500],
                "score": m.score,
                "kind": m.kind,
            }
            for m in matches
        ]
    }


@router.get("/export/jsonl")
async def export_training_jsonl(
    user: dict = Depends(require_role("founder")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PlainTextResponse:
    team_oid = parse_object_id(user["teamId"])
    cursor = db.brain_knowledge.find(
        {
            "teamId": team_oid,
            "quality": {"$in": ["accepted", "edited"]},
            "status": {"$ne": "deleted"},
            "kind": {"$in": ["qa", "marketing", "brand"]},
        }
    ).limit(5000)
    docs = await cursor.to_list(5000)
    lines = []
    for doc in docs:
        lines.append(
            json.dumps(
                {
                    "messages": [
                        {"role": "user", "content": doc.get("question", "")},
                        {"role": "assistant", "content": doc.get("answer", "")},
                    ],
                    "metadata": {
                        "quality": doc.get("quality"),
                        "taskType": doc.get("taskType"),
                        "kind": doc.get("kind"),
                    },
                },
                ensure_ascii=False,
            )
        )
    body = "\n".join(lines) + ("\n" if lines else "")
    await log_audit(db, user=user, action="export", resource="brain_export", meta={"rows": len(lines)})
    return PlainTextResponse(
        content=body,
        media_type="application/x-ndjson",
        headers={"Content-Disposition": "attachment; filename=novaro-brain-training.jsonl"},
    )
