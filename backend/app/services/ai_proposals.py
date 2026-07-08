"""Create and execute AI action proposals — never auto-send or auto-spend."""

from __future__ import annotations

from typing import Any, Literal

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.utils.crud import parse_object_id

ProposalRisk = Literal["draft", "send", "spend"]

# Actions that touch live spend or outbound messaging — require explicit confirm.
SEND_KINDS = frozenset(
    {
        "send_whatsapp",
        "send_whatsapp_broadcast",
        "send_sms",
        "send_email",
        "send_social_post",
        "publish_social_post",
    }
)
SPEND_KINDS = frozenset(
    {
        "pause_ad",
        "resume_ad",
        "change_ad_budget",
        "scale_ad",
        "ad_spend_change",
    }
)


def classify_risk(kind: str) -> ProposalRisk:
    if kind in SPEND_KINDS:
        return "spend"
    if kind in SEND_KINDS:
        return "send"
    return "draft"


def requires_confirm(kind: str) -> bool:
    return kind in SEND_KINDS or kind in SPEND_KINDS


async def create_proposal(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    kind: str,
    label: str,
    payload: dict[str, Any],
    user: dict,
    source: str = "assistant",
) -> dict[str, Any]:
    risk = classify_risk(kind)
    now = utc_now()
    doc = {
        "clientId": parse_object_id(client_id, "clientId"),
        "source": source,
        "action": {
            "kind": kind,
            "label": label,
            "risk": risk,
            "payload": payload,
            "requiresConfirm": requires_confirm(kind),
        },
        "status": "pending",
        "createdBy": user["_id"],
        "createdByName": user.get("name", ""),
        "reviewedBy": "",
        "reviewedAt": None,
        "reviewNote": "",
        "executedAt": None,
        "createdAt": now,
    }
    result = await db.ai_proposals.insert_one(doc)
    doc["_id"] = result.inserted_id
    return doc


async def execute_proposal(
    db: AsyncIOMotorDatabase,
    doc: dict[str, Any],
    *,
    confirm: bool,
) -> dict[str, Any]:
    action = doc.get("action", {})
    kind = action.get("kind", "")
    risk = action.get("risk", classify_risk(kind))
    payload = action.get("payload", {})

    if doc.get("status") != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Proposal must be approved before execution",
        )

    if risk in ("send", "spend") and not confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Set confirm=true to execute this action. "
                "Send and spend actions always require explicit human confirmation."
            ),
        )

    client_oid = doc["clientId"]
    now = utc_now()
    result: dict[str, Any] = {"kind": kind, "status": "done"}

    try:
        if kind == "save_whatsapp_broadcast_draft":
            insert = await db.messages.insert_one(
                {
                    "clientId": client_oid,
                    "type": "broadcast",
                    "channel": "whatsapp",
                    "body": payload.get("message", ""),
                    "segmentId": payload.get("segmentId"),
                    "status": "draft",
                    "createdAt": now,
                }
            )
            result["resourceId"] = str(insert.inserted_id)

        elif kind == "save_email_draft":
            insert = await db.email_campaigns.insert_one(
                {
                    "clientId": client_oid,
                    "name": payload.get("name", "AI draft"),
                    "subject": payload.get("subject", ""),
                    "bodyHtml": payload.get("bodyHtml", ""),
                    "status": "draft",
                    "createdAt": now,
                }
            )
            result["resourceId"] = str(insert.inserted_id)

        elif kind == "save_social_posts_draft":
            ids: list[str] = []
            for post in payload.get("posts", []):
                ins = await db.social_posts.insert_one(
                    {
                        "clientId": client_oid,
                        "platform": post.get("platform", "ig"),
                        "caption": post.get("caption", ""),
                        "scheduledAt": post.get("scheduledAt"),
                        "status": "draft",
                        "createdAt": now,
                    }
                )
                ids.append(str(ins.inserted_id))
            result["resourceIds"] = ids

        elif kind == "save_funnel_draft":
            insert = await db.funnels.insert_one(
                {
                    "clientId": client_oid,
                    "name": payload.get("name", "AI funnel"),
                    "steps": payload.get("steps", []),
                    "status": "draft",
                    "createdAt": now,
                }
            )
            result["resourceId"] = str(insert.inserted_id)

        elif kind == "save_strategy_draft":
            insert = await db.strategies.insert_one(
                {
                    "clientId": client_oid,
                    "goal": payload.get("goal", "AI strategy"),
                    "planMarkdown": payload.get("planMarkdown", ""),
                    "channels": payload.get("channels", []),
                    "kpis": payload.get("kpis", []),
                    "status": "draft",
                    "version": payload.get("version", 1),
                    "createdAt": now,
                }
            )
            result["resourceId"] = str(insert.inserted_id)

        elif kind == "save_task_draft":
            insert = await db.tasks.insert_one(
                {
                    "clientId": client_oid,
                    "title": payload.get("title", "AI task"),
                    "description": payload.get("description", ""),
                    "due": payload.get("dueDate"),
                    "status": "todo",
                    "priority": "medium",
                    "createdBy": str(doc.get("createdBy", "")),
                    "source": "ai_proposal",
                    "createdAt": now,
                }
            )
            result["resourceId"] = str(insert.inserted_id)

        elif kind == "save_invoice_draft":
            amount = float(payload.get("amountInr") or 0)
            insert = await db.invoices.insert_one(
                {
                    "clientId": client_oid,
                    "contactName": payload.get("contactName", ""),
                    "description": payload.get("description", ""),
                    "items": [
                        {
                            "description": payload.get("description", "Service"),
                            "qty": 1,
                            "rate": amount,
                        }
                    ],
                    "subtotal": amount,
                    "tax": 0,
                    "amount": amount,
                    "taxRate": 0,
                    "status": "draft",
                    "invoiceNumber": f"DRAFT-{int(now.timestamp())}",
                    "createdAt": now,
                    "updatedAt": now,
                }
            )
            result["resourceId"] = str(insert.inserted_id)

        elif kind in SEND_KINDS:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail=(
                    f"Direct send ({kind}) is not auto-executed. "
                    "Open the draft in Inbox/Email/Social and send manually after review."
                ),
            )

        elif kind in SPEND_KINDS:
            from app.services.ad_actions import execute_insight_action

            insight_id = payload.get("insightId")
            if not insight_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Missing insightId for spend action",
                )
            insight = await db.insights.find_one(
                {"_id": parse_object_id(insight_id, "insightId")}
            )
            if insight is None:
                raise HTTPException(status_code=404, detail="Linked insight not found")
            await execute_insight_action(db, insight, confirm=True)
            result["insightId"] = insight_id

        else:
            result["status"] = "noop"
            result["message"] = f"No executor for kind={kind}; saved as approved only."

    except HTTPException:
        raise
    except Exception as exc:
        await db.ai_proposals.update_one(
            {"_id": doc["_id"]},
            {"$set": {"status": "approved", "executionError": str(exc)}},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    await db.ai_proposals.update_one(
        {"_id": doc["_id"]},
        {"$set": {"status": "executed", "executedAt": now, "executionResult": result}},
    )
    return result
