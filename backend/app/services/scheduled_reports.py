"""Scheduled report delivery worker."""

from __future__ import annotations

import logging
import secrets
from datetime import UTC, datetime, timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.services.email_provider import send_email_with_attachment
from app.services.report import build_report_html, html_to_pdf
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)


def _compute_next_run(doc: dict) -> datetime:
    now = utc_now()
    freq = doc.get("frequency", "monthly")
    if freq == "weekly":
        target_dow = doc.get("dayOfWeek", 1)
        days_ahead = (target_dow - now.weekday()) % 7
        if days_ahead == 0 and doc.get("lastSentAt"):
            days_ahead = 7
        return (now + timedelta(days=days_ahead)).replace(hour=8, minute=0, second=0, microsecond=0)
    day = doc.get("dayOfMonth", 1)
    next_month = now.replace(day=1) + timedelta(days=32)
    try:
        nxt = next_month.replace(day=day, hour=8, minute=0, second=0, microsecond=0)
    except ValueError:
        nxt = next_month.replace(day=28, hour=8, minute=0, second=0, microsecond=0)
    if nxt <= now:
        nxt = (nxt.replace(day=1) + timedelta(days=32)).replace(day=day, hour=8, minute=0, second=0, microsecond=0)
    return nxt


async def ensure_next_run(db: AsyncIOMotorDatabase, doc: dict) -> None:
    if not doc.get("nextRunAt"):
        await db.scheduled_reports.update_one(
            {"_id": doc["_id"]},
            {"$set": {"nextRunAt": _compute_next_run(doc)}},
        )


async def create_report_share(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    range_key: str,
    expires_days: int,
    white_label: dict | None = None,
) -> dict:
    token = secrets.token_urlsafe(24)
    now = utc_now()
    doc = {
        "clientId": parse_object_id(client_id),
        "token": token,
        "range": range_key,
        "expiresAt": now + timedelta(days=expires_days),
        "viewCount": 0,
        "whiteLabel": white_label or {},
        "createdAt": now,
    }
    result = await db.report_shares.insert_one(doc)
    doc["_id"] = result.inserted_id
    base = settings.frontend_origin.rstrip("/")
    doc["url"] = f"{base}/r/{token}"
    return doc


async def get_valid_share(db: AsyncIOMotorDatabase, token: str) -> dict | None:
    doc = await db.report_shares.find_one({"token": token})
    if not doc:
        return None
    expires = doc.get("expiresAt")
    if expires:
        exp = expires if expires.tzinfo else expires.replace(tzinfo=UTC)
        if exp < utc_now():
            return None
    await db.report_shares.update_one({"_id": doc["_id"]}, {"$inc": {"viewCount": 1}})
    return doc


async def deliver_scheduled_report(db: AsyncIOMotorDatabase, schedule: dict) -> bool:
    client_id = str(schedule["clientId"])
    range_key = schedule.get("range", "30d")
    wl = schedule.get("whiteLabel") or {}

    try:
        html = await build_report_html(db, client_id, range_key, white_label=wl)
        pdf = html_to_pdf(html)
    except Exception:
        logger.exception("PDF generation failed for schedule %s", schedule.get("_id"))
        return False

    client = await db.clients.find_one({"_id": schedule["clientId"]})
    client_name = client.get("name", "Client") if client else "Client"
    brand = wl.get("brandName") or "Novaro AI"
    subject = f"{brand} — {client_name} Performance Report"

    share = await create_report_share(
        db,
        client_id=client_id,
        range_key=range_key,
        expires_days=30,
        white_label=wl,
    )
    share_url = share.get("url", "")

    body = (
        f"<p>Hi,</p><p>Your scheduled performance report for <strong>{client_name}</strong> "
        f"is attached.</p><p>You can also view it online: "
        f'<a href="{share_url}">{share_url}</a></p>'
        f"<p>— {brand}</p>"
    )

    recipients = schedule.get("recipients") or []
    if not recipients and client:
        email = (client.get("contact") or {}).get("email")
        if email:
            recipients = [email]

    sent_any = False
    for to in recipients:
        try:
            await send_email_with_attachment(
                to=to,
                subject=subject,
                html=body,
                attachment_bytes=pdf,
                attachment_name=f"{client_name.replace(' ', '-').lower()}-report.pdf",
            )
            sent_any = True
        except Exception:
            logger.exception("Failed to email report to %s", to)

    now = utc_now()
    await db.scheduled_reports.update_one(
        {"_id": schedule["_id"]},
        {"$set": {"lastSentAt": now, "nextRunAt": _compute_next_run(schedule)}},
    )
    return sent_any


async def run_scheduled_reports_worker(db: AsyncIOMotorDatabase) -> dict[str, int]:
    now = utc_now()
    due = await db.scheduled_reports.find(
        {"enabled": True, "nextRunAt": {"$lte": now}}
    ).to_list(50)

    sent = 0
    failed = 0
    for schedule in due:
        if await deliver_scheduled_report(db, schedule):
            sent += 1
        else:
            failed += 1

    # Initialize nextRunAt for enabled schedules missing it
    missing = await db.scheduled_reports.find({"enabled": True, "nextRunAt": None}).to_list(100)
    for doc in missing:
        await ensure_next_run(db, doc)

    return {"due": len(due), "sent": sent, "failed": failed}
