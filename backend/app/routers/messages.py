"""Unified inbox, send, broadcast."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.message import (
    BroadcastRequest,
    BroadcastResult,
    MessageCreate,
    MessageRead,
    ThreadSummary,
)
from app.models.whatsapp_template import (
    AutoReplyRule,
    MessagingSettings,
    WhatsAppTemplateCreate,
    WhatsAppTemplateRead,
    WhatsAppTemplateUpdate,
)
from app.models.common import PaginatedResponse, utc_now
from app.services.audit import log_audit
from app.services.messaging import (
    broadcast_to_segment,
    get_messaging_settings,
    send_outbound,
)
from app.utils.crud import (
    build_paginated_response,
    get_doc_or_404,
    model_to_doc,
    paginate,
    parse_object_id,
    serialize_doc,
)

router = APIRouter(prefix="/messages", tags=["messages"])


@router.get("/threads", response_model=list[ThreadSummary])
async def list_threads(
    client_id: str = Query(..., alias="clientId"),
    channel: str | None = None,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> list[ThreadSummary]:
    match: dict = {"clientId": parse_object_id(client_id, "clientId")}
    if channel in ("sms", "whatsapp"):
        match["channel"] = channel

    pipeline = [
        {"$match": match},
        {"$sort": {"createdAt": -1}},
        {
            "$group": {
                "_id": {"contactId": "$contactId", "channel": "$channel"},
                "lastBody": {"$first": "$body"},
                "lastAt": {"$first": "$createdAt"},
                "unread": {
                    "$sum": {
                        "$cond": [
                            {
                                "$and": [
                                    {"$eq": ["$direction", "inbound"]},
                                    {"$eq": ["$status", "received"]},
                                ]
                            },
                            1,
                            0,
                        ]
                    }
                },
            }
        },
        {"$sort": {"lastAt": -1}},
        {"$limit": 100},
    ]
    rows = await db.messages.aggregate(pipeline).to_list(100)
    threads: list[ThreadSummary] = []
    for row in rows:
        cid = row["_id"]["contactId"]
        ch = row["_id"]["channel"]
        contact = await db.contacts.find_one({"_id": cid})
        if not contact:
            continue
        phone = contact.get("whatsapp") if ch == "whatsapp" else contact.get("phone")
        if not phone:
            phone = contact.get("phone") or contact.get("whatsapp") or ""
        threads.append(
            ThreadSummary(
                contactId=str(cid),
                contactName=contact.get("name", "Unknown"),
                phone=phone,
                channel=ch,
                lastBody=row.get("lastBody", ""),
                lastAt=row.get("lastAt"),
                unread=row.get("unread", 0),
            )
        )
    return threads


@router.get("", response_model=PaginatedResponse[MessageRead])
async def list_messages(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    contact_id: str | None = Query(None, alias="contactId"),
    channel: str | None = None,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[MessageRead]:
    query: dict = {"clientId": parse_object_id(client_id, "clientId")}
    if contact_id:
        query["contactId"] = parse_object_id(contact_id, "contactId")
    if channel in ("sms", "whatsapp"):
        query["channel"] = channel
    docs, total = await paginate(
        db.messages, query, page, page_size, sort=[("createdAt", 1)]
    )
    contact_names: dict[str, str] = {}
    items: list[MessageRead] = []
    for doc in docs:
        s = serialize_doc(doc)
        cid = str(s.get("contactId", ""))
        if cid and cid not in contact_names:
            c = await db.contacts.find_one({"_id": parse_object_id(cid)})
            contact_names[cid] = c.get("name", "") if c else ""
        items.append(
            MessageRead.model_validate(
                {**s, "contactName": contact_names.get(cid)}
            )
        )
    return build_paginated_response(items, total, page, page_size, MessageRead)


@router.post("/send", response_model=MessageRead, status_code=status.HTTP_201_CREATED)
async def send_message(
    payload: MessageCreate,
    client_id: str = Query(..., alias="clientId"),
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MessageRead:
    try:
        doc = await send_outbound(
            db,
            client_id=client_id,
            contact_id=payload.contact_id,
            channel=payload.channel,
            body=payload.body,
            template_id=payload.template_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    mid = str(doc["_id"])
    await log_audit(
        db,
        user=user,
        action="send",
        resource="messages",
        resource_id=mid,
        client_id=client_id,
    )
    contact = await db.contacts.find_one(
        {"_id": parse_object_id(payload.contact_id)}
    )
    s = serialize_doc(doc)
    return MessageRead.model_validate(
        {**s, "contactName": contact.get("name") if contact else None}
    )


@router.post("/broadcast", response_model=BroadcastResult)
async def broadcast_messages(
    payload: BroadcastRequest,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BroadcastResult:
    if not payload.body and not payload.template_id:
        raise HTTPException(status_code=400, detail="body or templateId required")
    sent, skipped, errors = await broadcast_to_segment(
        db,
        client_id=payload.client_id,
        segment_id=payload.segment_id,
        channel=payload.channel,
        body=payload.body,
        template_id=payload.template_id,
    )
    await log_audit(
        db,
        user=user,
        action="broadcast",
        resource="messages",
        resource_id=payload.segment_id,
        client_id=payload.client_id,
        meta={"channel": payload.channel, "sent": sent},
    )
    return BroadcastResult(sent=sent, skipped=skipped, errors=errors)


@router.post("/threads/{contact_id}/read")
async def mark_thread_read(
    contact_id: str,
    client_id: str = Query(..., alias="clientId"),
    channel: str = Query(...),
    _user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict[str, int]:
    result = await db.messages.update_many(
        {
            "clientId": parse_object_id(client_id),
            "contactId": parse_object_id(contact_id),
            "channel": channel,
            "direction": "inbound",
            "status": "received",
        },
        {"$set": {"status": "read"}},
    )
    return {"updated": result.modified_count}


# --- WhatsApp templates ---


@router.get("/templates", response_model=PaginatedResponse[WhatsAppTemplateRead])
async def list_whatsapp_templates(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaginatedResponse[WhatsAppTemplateRead]:
    query = {"clientId": parse_object_id(client_id, "clientId")}
    docs, total = await paginate(
        db.whatsapp_templates, query, page, page_size, sort=[("createdAt", -1)]
    )
    return build_paginated_response(
        docs, total, page, page_size, WhatsAppTemplateRead
    )


@router.post(
    "/templates",
    response_model=WhatsAppTemplateRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_whatsapp_template(
    payload: WhatsAppTemplateCreate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> WhatsAppTemplateRead:
    doc = model_to_doc(payload)
    doc["createdAt"] = utc_now()
    result = await db.whatsapp_templates.insert_one(doc)
    tid = str(result.inserted_id)
    await log_audit(
        db,
        user=user,
        action="create",
        resource="whatsapp_templates",
        resource_id=tid,
        client_id=payload.client_id,
    )
    return WhatsAppTemplateRead.model_validate(
        await get_doc_or_404(db.whatsapp_templates, tid)
    )


@router.patch("/templates/{template_id}", response_model=WhatsAppTemplateRead)
async def update_whatsapp_template(
    template_id: str,
    payload: WhatsAppTemplateUpdate,
    user: dict = Depends(require_role("member")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> WhatsAppTemplateRead:
    updates = model_to_doc(payload, exclude_unset=True)
    if updates:
        await db.whatsapp_templates.update_one(
            {"_id": parse_object_id(template_id)},
            {"$set": updates},
        )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="whatsapp_templates",
        resource_id=template_id,
    )
    return WhatsAppTemplateRead.model_validate(
        await get_doc_or_404(db.whatsapp_templates, template_id)
    )


@router.get("/settings", response_model=MessagingSettings)
async def get_settings(
    client_id: str = Query(..., alias="clientId"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> MessagingSettings:
    doc = await get_messaging_settings(db, client_id)
    return MessagingSettings(clientId=client_id, **doc)


@router.put("/settings", response_model=MessagingSettings)
async def update_settings(
    payload: MessagingSettings,
    user: dict = Depends(require_role("manager")),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> MessagingSettings:
    doc = model_to_doc(payload)
    doc.pop("_id", None)
    await db.messaging_settings.update_one(
        {"clientId": parse_object_id(payload.client_id)},
        {"$set": doc},
        upsert=True,
    )
    await log_audit(
        db,
        user=user,
        action="update",
        resource="messaging_settings",
        client_id=payload.client_id,
    )
    updated = await get_messaging_settings(db, payload.client_id)
    return MessagingSettings(clientId=payload.client_id, **updated)
