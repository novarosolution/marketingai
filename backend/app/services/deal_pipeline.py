"""Pipeline deal logic: forecast, rotting alerts, stage automations, invoice handoff."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.models.invoice import InvoiceLineItem
from app.services.invoice_helpers import compute_totals, next_invoice_number
from app.utils.crud import get_doc_or_404, parse_object_id

DEFAULT_ROTTING_DAYS = 14

STAGE_PROBABILITIES = [20, 40, 60, 80, 95]


def stage_probability(stages: list[str], stage: str) -> int:
    if stage not in stages:
        return 10
    idx = stages.index(stage)
    if idx < len(STAGE_PROBABILITIES):
        return STAGE_PROBABILITIES[idx]
    return min(95, 10 + idx * 15)


def weighted_forecast(open_deals: list[dict]) -> float:
    return round(
        sum(d.get("value", 0) * d.get("probability", 0) / 100 for d in open_deals),
        2,
    )


def _reference_time(deal: dict) -> datetime:
    raw = deal.get("stageChangedAt") or deal.get("createdAt")
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=UTC)
    if isinstance(raw, str):
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            pass
    return utc_now()


def rotting_reason(deal: dict, *, rotting_days: int, now: datetime | None = None) -> str | None:
    now = now or utc_now()
    if deal.get("status") != "open":
        return None

    expected = deal.get("expectedClose")
    if expected:
        if isinstance(expected, str):
            try:
                expected_dt = datetime.fromisoformat(expected).replace(tzinfo=UTC)
            except ValueError:
                expected_dt = None
        else:
            expected_dt = datetime.combine(expected, datetime.min.time()).replace(tzinfo=UTC)
        if expected_dt and expected_dt.date() < now.date():
            return "overdue_close"

    stale_days = (now - _reference_time(deal)).days
    if stale_days >= rotting_days:
        return "stage_stale"
    return None


def days_stale(deal: dict, *, now: datetime | None = None) -> int:
    now = now or utc_now()
    return max(0, (now - _reference_time(deal)).days)


async def find_rotting_deals(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    pipeline_id: str | None = None,
    rotting_days: int | None = None,
) -> list[dict[str, Any]]:
    query: dict[str, Any] = {
        "clientId": parse_object_id(client_id, "clientId"),
        "status": "open",
    }
    if pipeline_id:
        query["pipelineId"] = parse_object_id(pipeline_id, "pipelineId")

    pipeline = None
    if pipeline_id:
        pipeline = await db.pipelines.find_one({"_id": parse_object_id(pipeline_id)})
    days_threshold = rotting_days or (pipeline or {}).get("rottingDays") or DEFAULT_ROTTING_DAYS

    deals = await db.deals.find(query).sort("value", -1).to_list(500)
    rotting: list[dict[str, Any]] = []
    now = utc_now()
    for deal in deals:
        reason = rotting_reason(deal, rotting_days=days_threshold, now=now)
        if not reason:
            continue
        rotting.append(
            {
                "dealId": str(deal["_id"]),
                "title": deal.get("title", ""),
                "stage": deal.get("stage", ""),
                "value": deal.get("value", 0),
                "daysStale": days_stale(deal, now=now),
                "reason": reason,
            }
        )
    return rotting


async def run_stage_automations(
    db: AsyncIOMotorDatabase,
    *,
    pipeline: dict,
    deal: dict,
    user: dict | None = None,
) -> list[str]:
    """Run pipeline stage automations when a deal enters a stage. Returns action labels."""
    automations = pipeline.get("stageAutomations") or []
    stage = deal.get("stage")
    ran: list[str] = []
    now = utc_now()

    for auto in automations:
        if auto.get("stage") != stage:
            continue
        action = auto.get("action")
        config = auto.get("config") or {}

        if action == "create_task":
            title = config.get("title") or f"Follow up: {deal.get('title', 'deal')}"
            await db.tasks.insert_one(
                {
                    "clientId": deal["clientId"],
                    "title": title,
                    "description": config.get("description", f"Auto-created when deal moved to {stage}"),
                    "status": "todo",
                    "priority": config.get("priority", "medium"),
                    "dueDate": now + timedelta(days=int(config.get("dueDays", 2))),
                    "assigneeId": deal.get("ownerId") or (user or {}).get("_id"),
                    "relatedType": "deal",
                    "relatedId": deal["_id"],
                    "createdAt": now,
                    "updatedAt": now,
                }
            )
            ran.append(f"task:{title}")

        elif action == "log_activity":
            contact_id = deal.get("contactId")
            if contact_id:
                await db.activities.insert_one(
                    {
                        "clientId": deal["clientId"],
                        "contactId": contact_id,
                        "type": "status",
                        "subject": config.get("subject", f"Deal moved to {stage}"),
                        "body": config.get("body", deal.get("title", "")),
                        "at": now,
                        "createdAt": now,
                    }
                )
                ran.append("activity:logged")

    return ran


async def create_invoice_from_won_deal(
    db: AsyncIOMotorDatabase,
    deal_id: str,
    *,
    user: dict,
    tax_rate: float = 18.0,
    due_days: int = 14,
) -> dict:
    deal = await get_doc_or_404(db.deals, deal_id)
    if deal.get("status") != "won":
        raise HTTPException(status_code=400, detail="Deal must be won before creating an invoice")

    existing_invoice_id = deal.get("invoiceId")
    if existing_invoice_id:
        return await get_doc_or_404(db.invoices, str(existing_invoice_id))

    contact_id = deal.get("contactId")
    if not contact_id:
        raise HTTPException(status_code=400, detail="Deal has no contact — link a contact first")

    contact = await get_doc_or_404(db.contacts, str(contact_id))
    client_id = str(deal["clientId"])
    items = [
        InvoiceLineItem(
            description=deal.get("title", "Services"),
            quantity=1,
            rate=float(deal.get("value", 0)),
            amount=float(deal.get("value", 0)),
        )
    ]
    normalized, subtotal, tax, amount = compute_totals(items, tax_rate)
    now = utc_now()
    due = now + timedelta(days=due_days)

    doc = {
        "clientId": parse_object_id(client_id),
        "contactId": contact["_id"],
        "items": normalized,
        "subtotal": subtotal,
        "tax": tax,
        "taxRate": tax_rate,
        "amount": amount,
        "currency": deal.get("currency", "INR"),
        "invoiceNumber": await next_invoice_number(db, client_id),
        "status": "draft",
        "dueDate": due,
        "paymentLink": "",
        "paymentProvider": "mock",
        "providerPaymentId": "",
        "contactName": contact.get("name", ""),
        "notes": f"Created from won deal: {deal.get('title', '')}",
        "dealId": deal["_id"],
        "sentAt": None,
        "paidAt": None,
        "createdAt": now,
        "updatedAt": now,
    }
    result = await db.invoices.insert_one(doc)
    invoice_id = result.inserted_id
    await db.deals.update_one(
        {"_id": deal["_id"]},
        {"$set": {"invoiceId": invoice_id, "updatedAt": now}},
    )
    created = await get_doc_or_404(db.invoices, str(invoice_id))
    return created


def validate_lost_reason(updates: dict, existing: dict) -> None:
    if updates.get("status") != "lost":
        return
    reason = updates.get("lostReason") or existing.get("lostReason")
    if not reason or not str(reason).strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="lostReason is required when marking a deal as lost",
        )
