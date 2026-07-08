"""Workflow engine: enrollments, step execution, delays."""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.email_provider import EmailDeliveryError, send_email
from app.services.messaging import send_outbound
from app.services.segments import contact_matches_rules
from app.utils.crud import get_doc_or_404, parse_object_id

logger = logging.getLogger(__name__)

_DURATION = re.compile(r"^(\d+)(m|h|d)$", re.I)


def parse_delay(value: str) -> timedelta:
    raw = (value or "1h").strip().lower()
    m = _DURATION.match(raw)
    if not m:
        try:
            return timedelta(minutes=max(1, int(raw)))
        except ValueError:
            return timedelta(hours=1)
    n, unit = int(m.group(1)), m.group(2).lower()
    if unit == "m":
        return timedelta(minutes=n)
    if unit == "h":
        return timedelta(hours=n)
    return timedelta(days=n)


def _personalize(text: str, contact: dict) -> str:
    name = contact.get("name", "there")
    first = name.split()[0] if name else "there"
    return (
        text.replace("{{name}}", name)
        .replace("{{first_name}}", first)
        .replace("{{email}}", contact.get("email", ""))
    )


def trigger_matches(trigger: dict, event: dict) -> bool:
    ttype = trigger.get("type")
    cfg = trigger.get("config") or {}
    if ttype == "form_submit":
        form_id = cfg.get("formId")
        return not form_id or str(form_id) == str(event.get("formId", ""))
    if ttype == "tag_added":
        tag = cfg.get("tag", "")
        return tag and tag in (event.get("tags") or [])
    if ttype == "stage_change":
        to_stage = cfg.get("toStage")
        from_stage = cfg.get("fromStage")
        if to_stage and event.get("toStage") != to_stage:
            return False
        if from_stage and event.get("fromStage") != from_stage:
            return False
        return True
    if ttype == "new_contact":
        return True
    if ttype == "webhook":
        key = cfg.get("key", "")
        return not key or key == event.get("key", "")
    if ttype == "datetime":
        return bool(event.get("scheduled"))
    return False


def _eval_condition(contact: dict, config: dict) -> bool:
    rules = [config] if config.get("field") else config.get("rules") or []
    if not rules:
        return True
    return contact_matches_rules(contact, rules)


def _step_index_by_id(steps: list[dict], step_id: str) -> int | None:
    for i, s in enumerate(steps):
        if s.get("id") == step_id:
            return i
    return None


async def _append_log(
    db: AsyncIOMotorDatabase, enrollment_id: str, message: str
) -> None:
    await db.workflow_enrollments.update_one(
        {"_id": parse_object_id(enrollment_id)},
        {
            "$push": {"logs": message},
            "$set": {"updatedAt": utc_now()},
        },
    )


async def execute_action(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    contact_id: str,
    config: dict,
    enrollment_id: str,
) -> None:
    action = config.get("action", "")
    contact = await get_doc_or_404(db.contacts, contact_id)

    if action == "add_tag":
        tag = config.get("tag", "")
        if tag:
            await db.contacts.update_one(
                {"_id": parse_object_id(contact_id)},
                {"$addToSet": {"tags": tag}},
            )
            await _append_log(db, enrollment_id, f"Added tag: {tag}")

    elif action == "remove_tag":
        tag = config.get("tag", "")
        if tag:
            await db.contacts.update_one(
                {"_id": parse_object_id(contact_id)},
                {"$pull": {"tags": tag}},
            )
            await _append_log(db, enrollment_id, f"Removed tag: {tag}")

    elif action == "change_stage":
        stage = config.get("stage", "")
        if stage:
            await db.contacts.update_one(
                {"_id": parse_object_id(contact_id)},
                {"$set": {"lifecycleStage": stage, "lastActivityAt": utc_now()}},
            )
            await _append_log(db, enrollment_id, f"Stage → {stage}")

    elif action == "create_task":
        title = config.get("title", "Workflow task")
        body = _personalize(config.get("body", title), contact)
        await db.tasks.insert_one(
            {
                "clientId": parse_object_id(client_id),
                "title": title,
                "assigneeId": config.get("assigneeId", ""),
                "assigneeName": "",
                "due": None,
                "status": "todo",
                "priority": config.get("priority", "medium"),
                "relatedTo": {"type": "contact", "id": contact_id},
                "createdBy": "workflow",
                "createdAt": utc_now(),
                "updatedAt": utc_now(),
            }
        )
        await _append_log(db, enrollment_id, f"Task created: {title}")

    elif action == "notify_team":
        msg = _personalize(config.get("message", "Workflow notification"), contact)
        await db.audit_logs.insert_one(
            {
                "clientId": parse_object_id(client_id),
                "action": "workflow_notify",
                "resource": "contacts",
                "resourceId": contact_id,
                "meta": {"message": msg, "enrollmentId": enrollment_id},
                "createdAt": utc_now(),
            }
        )
        await _append_log(db, enrollment_id, f"Team notified: {msg[:80]}")

    elif action == "send_email":
        to = contact.get("email", "")
        if not to:
            raise ValueError("Contact has no email")
        subject = _personalize(config.get("subject", "Update from Novaro"), contact)
        html = _personalize(
            config.get("body") or config.get("html", "<p>Hi {{name}},</p>"),
            contact,
        )
        await send_email(to=to, subject=subject, html=html)
        await _append_log(db, enrollment_id, f"Email sent: {subject[:60]}")

    elif action == "send_sms":
        body = _personalize(config.get("body", ""), contact)
        await send_outbound(
            db,
            client_id=client_id,
            contact_id=contact_id,
            channel="sms",
            body=body,
        )
        await _append_log(db, enrollment_id, "SMS sent")

    elif action == "send_whatsapp":
        body = _personalize(config.get("body", ""), contact)
        await send_outbound(
            db,
            client_id=client_id,
            contact_id=contact_id,
            channel="whatsapp",
            body=body,
            template_id=config.get("templateId"),
        )
        await _append_log(db, enrollment_id, "WhatsApp sent")

    elif action == "send_review_request":
        from app.services.review_requests import send_review_request

        channels = config.get("channels") or ["whatsapp", "email"]
        trigger = config.get("trigger") or "purchase"
        await send_review_request(
            db,
            client_id=client_id,
            contact_id=contact_id,
            channels=channels,
            trigger=trigger,
            google_link=config.get("googleLink", ""),
            fb_link=config.get("fbLink", ""),
        )
        await _append_log(db, enrollment_id, f"Review request sent ({trigger})")

    elif action == "call_webhook":
        url = config.get("url", "")
        if not url:
            raise ValueError("Webhook URL required")
        payload = {
            "contactId": contact_id,
            "clientId": client_id,
            "enrollmentId": enrollment_id,
            "contact": {
                "name": contact.get("name"),
                "email": contact.get("email"),
                "phone": contact.get("phone"),
            },
        }
        async with httpx.AsyncClient(timeout=20) as client:
            res = await client.post(url, json=payload)
        await _append_log(
            db, enrollment_id, f"Webhook {url} → {res.status_code}"
        )
    else:
        raise ValueError(f"Unknown action: {action}")


async def enroll_contact(
    db: AsyncIOMotorDatabase,
    *,
    workflow_id: str,
    contact_id: str,
    context: dict | None = None,
) -> str | None:
    wf = await get_doc_or_404(db.workflows, workflow_id)
    if not wf.get("active"):
        return None

    wf_oid = parse_object_id(workflow_id)
    contact_oid = parse_object_id(contact_id)
    existing = await db.workflow_enrollments.find_one(
        {
            "workflowId": wf_oid,
            "contactId": contact_oid,
            "status": {"$in": ["active", "waiting"]},
        }
    )
    if existing:
        return str(existing["_id"])

    now = utc_now()
    doc = {
        "workflowId": wf_oid,
        "clientId": wf["clientId"],
        "contactId": contact_oid,
        "status": "active",
        "currentStepIndex": 0,
        "resumeAt": None,
        "context": context or {},
        "startedAt": now,
        "updatedAt": now,
        "completedAt": None,
        "logs": [f"Enrolled at {now.isoformat()}"],
    }
    result = await db.workflow_enrollments.insert_one(doc)
    eid = str(result.inserted_id)
    await run_enrollment(db, eid)
    return eid


async def run_enrollment(db: AsyncIOMotorDatabase, enrollment_id: str) -> None:
    enrollment = await get_doc_or_404(db.workflow_enrollments, enrollment_id)
    if enrollment.get("status") not in ("active", "waiting"):
        return

    wf = await get_doc_or_404(db.workflows, str(enrollment["workflowId"]))
    steps = wf.get("steps") or []
    contact_id = str(enrollment.get("contactId", ""))
    if not contact_id:
        await _fail(db, enrollment_id, "No contact on enrollment")
        return

    contact = await get_doc_or_404(db.contacts, contact_id)
    step_index = enrollment.get("currentStepIndex", 0)
    client_id = str(enrollment["clientId"])

    await db.workflow_enrollments.update_one(
        {"_id": parse_object_id(enrollment_id)},
        {"$set": {"status": "active", "resumeAt": None, "updatedAt": utc_now()}},
    )

    while step_index < len(steps):
        step = steps[step_index]
        stype = step.get("type", "action")
        config = step.get("config") or {}
        label = step.get("label") or stype

        try:
            if stype == "delay":
                duration = parse_delay(config.get("duration", "1h"))
                resume_at = utc_now() + duration
                await db.workflow_enrollments.update_one(
                    {"_id": parse_object_id(enrollment_id)},
                    {
                        "$set": {
                            "status": "waiting",
                            "currentStepIndex": step_index + 1,
                            "resumeAt": resume_at,
                            "updatedAt": utc_now(),
                        },
                        "$push": {
                            "logs": f"Delay until {resume_at.isoformat()} ({config.get('duration', '1h')})"
                        },
                    },
                )
                return

            if stype == "condition":
                ok = _eval_condition(contact, config)
                await _append_log(
                    db, enrollment_id, f"Condition '{label}': {'pass' if ok else 'fail'}"
                )
                if not ok:
                    skip = int(config.get("skipSteps", 1))
                    step_index += max(1, skip)
                    continue

            elif stype == "branch":
                ok = _eval_condition(contact, config.get("condition") or config)
                target = config.get("trueStepId") if ok else config.get("falseStepId")
                await _append_log(
                    db,
                    enrollment_id,
                    f"Branch '{label}': → {target or 'next'}",
                )
                if target:
                    idx = _step_index_by_id(steps, target)
                    if idx is not None:
                        step_index = idx
                        continue
                step_index += 1
                continue

            elif stype == "action":
                await execute_action(
                    db,
                    client_id=client_id,
                    contact_id=contact_id,
                    config=config,
                    enrollment_id=enrollment_id,
                )
                contact = await get_doc_or_404(db.contacts, contact_id)

        except (ValueError, EmailDeliveryError) as exc:
            await _fail(db, enrollment_id, f"Step '{label}' failed: {exc}")
            return
        except Exception as exc:
            logger.exception("Workflow step error")
            await _fail(db, enrollment_id, f"Step '{label}' error: {exc}")
            return

        step_index += 1
        await db.workflow_enrollments.update_one(
            {"_id": parse_object_id(enrollment_id)},
            {"$set": {"currentStepIndex": step_index, "updatedAt": utc_now()}},
        )

    now = utc_now()
    await db.workflow_enrollments.update_one(
        {"_id": parse_object_id(enrollment_id)},
        {
            "$set": {
                "status": "completed",
                "completedAt": now,
                "updatedAt": now,
            },
            "$push": {"logs": "Workflow completed"},
        },
    )


async def _fail(db: AsyncIOMotorDatabase, enrollment_id: str, message: str) -> None:
    await db.workflow_enrollments.update_one(
        {"_id": parse_object_id(enrollment_id)},
        {
            "$set": {"status": "failed", "updatedAt": utc_now()},
            "$push": {"logs": message},
        },
    )


async def emit_workflow_event(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    trigger_type: str,
    contact_id: str,
    event: dict | None = None,
) -> list[str]:
    """Find matching active workflows and enroll the contact."""
    event = event or {}
    client_oid = parse_object_id(client_id)
    enrolled: list[str] = []

    async for wf in db.workflows.find(
        {"clientId": client_oid, "active": True, "trigger.type": trigger_type}
    ):
        if not trigger_matches(wf.get("trigger") or {}, event):
            continue
        eid = await enroll_contact(
            db,
            workflow_id=str(wf["_id"]),
            contact_id=contact_id,
            context={"trigger": trigger_type, **event},
        )
        if eid:
            enrolled.append(eid)
    return enrolled


async def process_due_enrollments(db: AsyncIOMotorDatabase) -> int:
    """Resume enrollments whose delay has elapsed."""
    now = utc_now()
    count = 0
    cursor = db.workflow_enrollments.find(
        {"status": "waiting", "resumeAt": {"$lte": now}}
    )
    async for doc in cursor:
        await run_enrollment(db, str(doc["_id"]))
        count += 1
    return count


async def process_datetime_triggers(db: AsyncIOMotorDatabase) -> int:
    """Run scheduled workflows (daily or interval)."""
    now = utc_now()
    count = 0
    async for wf in db.workflows.find(
        {"active": True, "trigger.type": "datetime"}
    ):
        cfg = (wf.get("trigger") or {}).get("config") or {}
        last_run = cfg.get("lastRunAt")
        repeat = cfg.get("repeat", "daily")
        at_time = cfg.get("at", "09:00")
        segment_id = cfg.get("segmentId")

        should_run = False
        if repeat == "interval":
            hours = int(cfg.get("intervalHours", 24))
            if not last_run:
                should_run = True
            else:
                last_dt = datetime.fromisoformat(last_run.replace("Z", "+00:00"))
                should_run = now - last_dt >= timedelta(hours=hours)
        else:
            try:
                hh, mm = at_time.split(":")
                due = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
            except ValueError:
                due = now.replace(hour=9, minute=0, second=0, microsecond=0)
            if not last_run and now >= due:
                should_run = True
            elif last_run:
                last_dt = datetime.fromisoformat(last_run.replace("Z", "+00:00"))
                should_run = last_dt.date() < now.date() and now >= due
            else:
                should_run = now >= due

        if not should_run:
            continue

        client_id = str(wf["clientId"])
        wf_id = str(wf["_id"])
        contacts: list[dict] = []

        if segment_id:
            from app.services.segments import evaluate_segment_contacts

            seg = await db.segments.find_one({"_id": parse_object_id(segment_id)})
            if seg:
                contacts = await evaluate_segment_contacts(
                    db,
                    client_id=client_id,
                    rules=seg.get("rules") or [],
                    limit=500,
                )
        else:
            async for c in db.contacts.find({"clientId": wf["clientId"]}).limit(100):
                contacts.append(c)

        for contact in contacts:
            await enroll_contact(
                db,
                workflow_id=wf_id,
                contact_id=str(contact["_id"]),
                context={"scheduled": True},
            )
            count += 1

        trigger_doc = dict(wf.get("trigger") or {})
        cfg = dict(trigger_doc.get("config") or {})
        cfg["lastRunAt"] = now.isoformat()
        trigger_doc["config"] = cfg
        await db.workflows.update_one(
            {"_id": wf["_id"]},
            {"$set": {"trigger": trigger_doc}},
        )
    return count


async def run_workflow_worker(db: AsyncIOMotorDatabase) -> dict[str, int]:
    due = await process_due_enrollments(db)
    scheduled = await process_datetime_triggers(db)
    return {"resumed": due, "scheduled": scheduled}
