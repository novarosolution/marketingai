"""Team activity feed aggregation."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.utils.crud import parse_object_id, serialize_doc


async def get_team_feed(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    limit: int = 50,
) -> list[dict]:
    cid = parse_object_id(client_id)
    items: list[dict] = []

    tasks = (
        await db.tasks.find({"clientId": cid})
        .sort("updatedAt", -1)
        .limit(15)
        .to_list(15)
    )
    for t in tasks:
        items.append(
            {
                "kind": "task",
                "at": t.get("updatedAt") or t.get("createdAt"),
                "title": t.get("title", ""),
                "meta": {
                    "status": t.get("status"),
                    "assigneeName": t.get("assigneeName", ""),
                    "taskId": str(t["_id"]),
                },
            }
        )

    comments = (
        await db.record_comments.find({"clientId": cid})
        .sort("createdAt", -1)
        .limit(15)
        .to_list(15)
    )
    for c in comments:
        items.append(
            {
                "kind": "comment",
                "at": c.get("createdAt"),
                "title": f"{c.get('authorName', 'Someone')} commented on {c.get('resourceType', 'record')}",
                "meta": {
                    "body": (c.get("body") or "")[:120],
                    "resourceType": c.get("resourceType"),
                    "resourceId": c.get("resourceId"),
                },
            }
        )

    approvals = (
        await db.approval_requests.find({"clientId": cid})
        .sort("createdAt", -1)
        .limit(10)
        .to_list(10)
    )
    for a in approvals:
        items.append(
            {
                "kind": "approval",
                "at": a.get("reviewedAt") or a.get("createdAt"),
                "title": f"Approval {a.get('status')} — {a.get('resourceLabel', a.get('resourceType', ''))}",
                "meta": {
                    "status": a.get("status"),
                    "requestedByName": a.get("requestedByName", ""),
                    "approvalId": str(a["_id"]),
                },
            }
        )

    audits = (
        await db.audit_logs.find({"clientId": cid})
        .sort("at", -1)
        .limit(10)
        .to_list(10)
    )
    for log in audits:
        items.append(
            {
                "kind": "audit",
                "at": log.get("at"),
                "title": f"{log.get('action', 'update')} {log.get('resource', '')}",
                "meta": serialize_doc(log.get("meta") or {}),
            }
        )

    items.sort(key=lambda x: x.get("at") or "", reverse=True)
    return items[:limit]
