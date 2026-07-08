"""CRM contacts API."""

from __future__ import annotations

import csv
import io

from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse, Response
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.common import PaginatedResponse, utc_now
from app.models.contact import (
    ContactCreate,
    ContactImportResult,
    ContactMergeRequest,
    ContactRead,
    ContactUpdate,
    LifecycleStage,
    ScoreEventRequest,
)
from app.services.audit import log_audit
from app.services.contact_dedup import find_duplicate_groups, merge_contacts
from app.services.contact_dpdp import erase_contact_data, export_contact_data, export_contact_json
from app.services.contact_import import import_contacts_with_mapping
from app.services.lead_scoring import apply_score_event
from app.services.segments import evaluate_segment_contacts
from app.services.workflow_engine import emit_workflow_event
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
)

router = APIRouter(prefix="/contacts", tags=["contacts"])

CONTACT_SORT: dict[str, list[tuple[str, int]]] = {
    "score": [("score", -1), ("createdAt", -1)],
    "name": [("name", 1)],
    "created": [("createdAt", -1)],
    "activity": [("lastActivityAt", -1), ("createdAt", -1)],
}


def _contact_query(
    *,
    client_id: str | None,
    stage: LifecycleStage | None,
    tag: str | None,
    owner_id: str | None,
    q: str | None,
) -> dict:
    query: dict = {}
    if client_id:
        query["clientId"] = parse_object_id(client_id, "clientId")
    if stage:
        query["lifecycleStage"] = stage
    if tag:
        query["tags"] = tag
    if owner_id:
        query["ownerId"] = parse_object_id(owner_id, "ownerId")
    if q:
        query["$or"] = [
            {"name": {"$regex": q, "$options": "i"}},
            {"email": {"$regex": q, "$options": "i"}},
            {"phone": {"$regex": q, "$options": "i"}},
            {"whatsapp": {"$regex": q, "$options": "i"}},
        ]
    return query


@router.get("", response_model=PaginatedResponse[ContactRead])
async def list_contacts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str | None = Query(None, alias="clientId"),
    stage: LifecycleStage | None = Query(None, alias="lifecycleStage"),
    tag: str | None = None,
    owner_id: str | None = Query(None, alias="ownerId"),
    segment_id: str | None = Query(None, alias="segmentId"),
    sort_by: str = Query("score", alias="sortBy"),
    q: str | None = Query(None, description="Search name, email, phone"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[ContactRead]:
    query = _contact_query(
        client_id=client_id, stage=stage, tag=tag, owner_id=owner_id, q=q
    )
    if segment_id and client_id:
        segment = await get_doc_or_404(db.segments, segment_id)
        if str(segment.get("clientId")) != str(parse_object_id(client_id)):
            raise HTTPException(status_code=400, detail="Segment does not belong to client")
        matched = await evaluate_segment_contacts(
            db,
            client_id=client_id,
            rules=segment.get("rules") or [],
            limit=5000,
        )
        ids = [c["_id"] for c in matched]
        query["_id"] = {"$in": ids} if ids else {"$in": []}
    sort = CONTACT_SORT.get(sort_by, CONTACT_SORT["score"])
    docs, total = await paginate(
        db.contacts, query, page, page_size, sort=sort
    )
    return build_paginated_response(docs, total, page, page_size, ContactRead)


@router.post("", response_model=ContactRead, status_code=status.HTTP_201_CREATED)
async def create_contact(
    payload: ContactCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ContactRead:
    doc = model_to_doc(payload)
    doc["createdAt"] = utc_now()
    if not doc.get("lastActivityAt"):
        doc["lastActivityAt"] = utc_now()
    result = await db.contacts.insert_one(doc)
    cid = str(result.inserted_id)
    await log_audit(
        db,
        user=user,
        action="create",
        resource="contacts",
        resource_id=cid,
        client_id=payload.client_id,
    )
    created = await get_doc_or_404(db.contacts, cid)
    await emit_workflow_event(
        db,
        client_id=payload.client_id,
        trigger_type="new_contact",
        contact_id=cid,
        event={},
    )
    return ContactRead.model_validate(created)


@router.post("/import", response_model=ContactImportResult)
async def import_contacts_csv(
    client_id: str = Query(..., alias="clientId"),
    file: UploadFile = File(...),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ContactImportResult:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a CSV file")

    content = await file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8") from exc

    reader = csv.DictReader(io.StringIO(text))
    imported = 0
    skipped = 0
    errors: list[str] = []
    client_oid = parse_object_id(client_id, "clientId")
    now = utc_now()

    for i, row in enumerate(reader, start=2):
        name = (row.get("name") or row.get("Name") or "").strip()
        if not name:
            skipped += 1
            errors.append(f"Row {i}: missing name")
            continue
        tags_raw = row.get("tags") or row.get("Tags") or ""
        tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
        stage = (row.get("lifecycleStage") or row.get("stage") or "lead").strip().lower()
        if stage not in ("lead", "mql", "sql", "customer", "lost"):
            stage = "lead"
        doc = {
            "clientId": client_oid,
            "name": name,
            "email": (row.get("email") or row.get("Email") or "").strip(),
            "phone": (row.get("phone") or row.get("Phone") or "").strip(),
            "whatsapp": (row.get("whatsapp") or row.get("WhatsApp") or "").strip(),
            "source": (row.get("source") or row.get("Source") or "csv_import").strip(),
            "tags": tags,
            "lifecycleStage": stage,
            "score": 0,
            "ownerId": None,
            "lastActivityAt": now,
            "customFields": {},
            "createdAt": now,
        }
        await db.contacts.insert_one(doc)
        imported += 1

    await log_audit(
        db,
        user=user,
        action="import",
        resource="contacts",
        resource_id=client_id,
        client_id=client_id,
        meta={"imported": imported, "skipped": skipped},
    )
    return ContactImportResult(imported=imported, skipped=skipped, errors=errors[:20])


@router.post("/import/preview")
async def preview_import_csv(
    file: UploadFile = File(...),
    _user: dict = Depends(require_role("member")),
) -> dict:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a CSV file")
    content = await file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8") from exc
    reader = csv.DictReader(io.StringIO(text))
    headers = reader.fieldnames or []
    sample: list[dict[str, str]] = []
    for i, row in enumerate(reader):
        if i >= 3:
            break
        sample.append({k: (row.get(k) or "") for k in headers})
    return {"headers": headers, "sampleRows": sample}


@router.post("/import/mapped", response_model=ContactImportResult)
async def import_contacts_mapped(
    client_id: str = Query(..., alias="clientId"),
    file: UploadFile = File(...),
    column_map: str = Form("{}", alias="columnMap"),
    dedupe_by_email: bool = Form(True, alias="dedupeByEmail"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ContactImportResult:
    import json

    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a CSV file")
    content = await file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8") from exc
    try:
        mapping = json.loads(column_map) if column_map else {}
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="columnMap must be JSON") from exc

    result = await import_contacts_with_mapping(
        db,
        client_id=client_id,
        csv_text=text,
        column_map=mapping,
        dedupe_by_email=dedupe_by_email,
    )
    await log_audit(
        db,
        user=user,
        action="import",
        resource="contacts",
        resource_id=client_id,
        client_id=client_id,
        meta=result,
    )
    return ContactImportResult.model_validate(result)


@router.get("/duplicates")
async def list_duplicate_groups(
    client_id: str = Query(..., alias="clientId"),
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    groups = await find_duplicate_groups(db, client_id=client_id)
    return {"groups": groups, "total": len(groups)}


@router.post("/merge")
async def merge_duplicate_contacts(
    payload: ContactMergeRequest,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    result = await merge_contacts(
        db,
        primary_id=payload.primary_id,
        secondary_ids=payload.secondary_ids,
        user_name=user.get("name", "User"),
    )
    primary = await get_doc_or_404(db.contacts, payload.primary_id)
    await log_audit(
        db,
        user=user,
        action="merge",
        resource="contacts",
        resource_id=payload.primary_id,
        client_id=str(primary.get("clientId", "")),
        meta={"mergedIds": result["mergedIds"]},
    )
    return {
        "primaryId": result["primaryId"],
        "mergedIds": result["mergedIds"],
        "contact": ContactRead.model_validate(primary),
    }


@router.get("/{contact_id}/export")
async def export_contact_dpdp(
    contact_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Response:
    contact = await get_doc_or_404(db.contacts, contact_id)
    payload = await export_contact_data(db, contact_id)
    await log_audit(
        db,
        user=user,
        action="export",
        resource="contacts",
        resource_id=contact_id,
        client_id=str(contact.get("clientId", "")),
        meta={"dpdp": True},
    )
    return Response(
        content=export_contact_json(payload),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="contact-{contact_id}-export.json"'
        },
    )


@router.post("/{contact_id}/erase")
async def erase_contact_dpdp(
    contact_id: str,
    reason: str = Query("DPDP erasure request"),
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> JSONResponse:
    contact = await get_doc_or_404(db.contacts, contact_id)
    result = await erase_contact_data(db, contact_id, reason=reason)
    await log_audit(
        db,
        user=user,
        action="erase",
        resource="contacts",
        resource_id=contact_id,
        client_id=str(contact.get("clientId", "")),
        meta={"reason": reason, "dpdp": True},
    )
    return JSONResponse(result)


@router.get("/{contact_id}", response_model=ContactRead)
async def get_contact(
    contact_id: str,
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ContactRead:
    doc = await get_doc_or_404(db.contacts, contact_id)
    return ContactRead.model_validate(doc)


@router.patch("/{contact_id}", response_model=ContactRead)
async def update_contact(
    contact_id: str,
    payload: ContactUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ContactRead:
    existing = await get_doc_or_404(db.contacts, contact_id)
    updates = model_to_doc(payload, exclude_unset=True)
    if not updates:
        return ContactRead.model_validate(existing)
    old_tags = set(existing.get("tags") or [])
    old_stage = existing.get("lifecycleStage")
    updates["lastActivityAt"] = utc_now()
    await db.contacts.update_one(
        {"_id": parse_object_id(contact_id)}, {"$set": updates}
    )
    client_id_str = str(existing.get("clientId", ""))
    new_tags = set(updates.get("tags") or existing.get("tags") or [])
    added_tags = new_tags - old_tags
    for tag in added_tags:
        await emit_workflow_event(
            db,
            client_id=client_id_str,
            trigger_type="tag_added",
            contact_id=contact_id,
            event={"tags": list(added_tags), "tag": tag},
        )
    if "lifecycleStage" in updates and updates["lifecycleStage"] != old_stage:
        await emit_workflow_event(
            db,
            client_id=client_id_str,
            trigger_type="stage_change",
            contact_id=contact_id,
            event={
                "fromStage": old_stage,
                "toStage": updates["lifecycleStage"],
            },
        )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="contacts",
        resource_id=contact_id,
        client_id=str(existing.get("clientId", "")),
        meta={"fields": list(updates.keys())},
    )
    doc = await get_doc_or_404(db.contacts, contact_id)
    return ContactRead.model_validate(doc)


@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(
    contact_id: str,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    existing = await get_doc_or_404(db.contacts, contact_id)
    await db.activities.delete_many({"contactId": ObjectId(contact_id)})
    result = await db.contacts.delete_one({"_id": parse_object_id(contact_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Contact not found")
    await log_audit(
        db,
        user=user,
        action="delete",
        resource="contacts",
        resource_id=contact_id,
        client_id=str(existing.get("clientId", "")),
    )


@router.post("/{contact_id}/score-events")
async def record_score_event(
    contact_id: str,
    payload: ScoreEventRequest,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    contact = await get_doc_or_404(db.contacts, contact_id)
    new_score = await apply_score_event(
        db,
        contact_id=contact_id,
        event_type=payload.event_type,
        client_id=str(contact.get("clientId", "")),
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="contacts",
        resource_id=contact_id,
        client_id=str(contact.get("clientId", "")),
        meta={"scoreEvent": payload.event_type, "newScore": new_score},
    )
    return {"contactId": contact_id, "score": new_score, "eventType": payload.event_type}
