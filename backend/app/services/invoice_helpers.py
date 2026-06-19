"""Invoice totals, numbering, and overdue status."""

from __future__ import annotations

from datetime import UTC, datetime

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.models.invoice import InvoiceLineItem
from app.utils.crud import parse_object_id


def compute_totals(
    items: list[InvoiceLineItem | dict],
    tax_rate: float,
) -> tuple[list[dict], float, float, float]:
    normalized: list[dict] = []
    subtotal = 0.0
    for raw in items:
        if isinstance(raw, InvoiceLineItem):
            item = raw.model_dump()
        else:
            item = dict(raw)
        qty = float(item.get("quantity", 1))
        rate = float(item.get("rate", 0))
        amount = round(qty * rate, 2)
        item["amount"] = amount
        normalized.append(item)
        subtotal += amount
    subtotal = round(subtotal, 2)
    tax = round(subtotal * (tax_rate / 100), 2)
    total = round(subtotal + tax, 2)
    return normalized, subtotal, tax, total


async def next_invoice_number(db: AsyncIOMotorDatabase, client_id: str) -> str:
    count = await db.invoices.count_documents({"clientId": parse_object_id(client_id)})
    prefix = client_id[-4:].upper()
    return f"INV-{prefix}-{count + 1:04d}"


async def next_estimate_number(db: AsyncIOMotorDatabase, client_id: str) -> str:
    count = await db.estimates.count_documents({"clientId": parse_object_id(client_id)})
    prefix = client_id[-4:].upper()
    return f"EST-{prefix}-{count + 1:04d}"


async def mark_overdue_invoices(db: AsyncIOMotorDatabase) -> int:
    now = utc_now()
    result = await db.invoices.update_many(
        {
            "status": {"$in": ["sent"]},
            "dueDate": {"$lt": now},
        },
        {"$set": {"status": "overdue", "updatedAt": now}},
    )
    return result.modified_count


async def get_invoice_stats(db: AsyncIOMotorDatabase, client_id: str) -> dict:
    cid = parse_object_id(client_id)
    now = utc_now()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    pipeline_outstanding = [
        {"$match": {"clientId": cid, "status": {"$in": ["sent", "overdue"]}}},
        {"$group": {"_id": None, "total": {"$sum": "$amount"}}},
    ]
    pipeline_paid = [
        {
            "$match": {
                "clientId": cid,
                "status": "paid",
                "paidAt": {"$gte": month_start},
            }
        },
        {"$group": {"_id": None, "total": {"$sum": "$amount"}}},
    ]
    outstanding = await db.invoices.aggregate(pipeline_outstanding).to_list(1)
    paid_month = await db.invoices.aggregate(pipeline_paid).to_list(1)

    draft_count = await db.invoices.count_documents({"clientId": cid, "status": "draft"})
    sent_count = await db.invoices.count_documents({"clientId": cid, "status": "sent"})
    paid_count = await db.invoices.count_documents({"clientId": cid, "status": "paid"})
    overdue_count = await db.invoices.count_documents({"clientId": cid, "status": "overdue"})

    return {
        "totalOutstanding": (outstanding[0]["total"] if outstanding else 0),
        "totalPaidMonth": (paid_month[0]["total"] if paid_month else 0),
        "overdueCount": overdue_count,
        "draftCount": draft_count,
        "sentCount": sent_count,
        "paidCount": paid_count,
        "currency": "INR",
    }
