"""Team activity feed aggregation."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.utils.crud import parse_object_id, serialize_doc


def _feed_at(val) -> str | None:
    if val is None:
        return None
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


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
                "at": _feed_at(t.get("updatedAt") or t.get("createdAt")),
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
                "at": _feed_at(c.get("createdAt")),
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
                "at": _feed_at(a.get("reviewedAt") or a.get("createdAt")),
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
                "at": _feed_at(log.get("at")),
                "title": f"{log.get('action', 'update')} {log.get('resource', '')}",
                "meta": serialize_doc(log.get("meta") or {}),
            }
        )

    items.sort(key=lambda x: x.get("at") or "", reverse=True)
    return items[:limit]


async def get_founder_team_feed(
    db: AsyncIOMotorDatabase,
    team_id,
    *,
    limit: int = 15,
) -> list[dict]:
    """Agency-wide activity feed for founder command center."""
    from app.services.client_access import sub_account_ids_for_team

    sub_ids = await sub_account_ids_for_team(db, team_id)
    clients = await db.clients.find({"subAccountId": {"$in": sub_ids}}, {"name": 1}).to_list(500)
    if not clients:
        return []

    client_names = {str(c["_id"]): c.get("name", "") for c in clients}
    client_oids = [c["_id"] for c in clients]
    items: list[dict] = []

    tasks = (
        await db.tasks.find({"clientId": {"$in": client_oids}})
        .sort("updatedAt", -1)
        .limit(20)
        .to_list(20)
    )
    for t in tasks:
        cid = str(t.get("clientId", ""))
        items.append(
            {
                "kind": "task",
                "at": _feed_at(t.get("updatedAt") or t.get("createdAt")),
                "title": t.get("title", ""),
                "clientId": cid,
                "clientName": client_names.get(cid, ""),
                "meta": {
                    "status": t.get("status"),
                    "taskId": str(t["_id"]),
                },
            }
        )

    approvals = (
        await db.approval_requests.find({"clientId": {"$in": client_oids}})
        .sort("createdAt", -1)
        .limit(15)
        .to_list(15)
    )
    for a in approvals:
        cid = str(a.get("clientId", ""))
        items.append(
            {
                "kind": "approval",
                "at": _feed_at(a.get("reviewedAt") or a.get("createdAt")),
                "title": f"Approval {a.get('status')} — {a.get('resourceLabel', a.get('resourceType', ''))}",
                "clientId": cid,
                "clientName": client_names.get(cid, ""),
                "meta": {"status": a.get("status"), "approvalId": str(a["_id"])},
            }
        )

    audits = (
        await db.audit_logs.find({"clientId": {"$in": client_oids}})
        .sort("at", -1)
        .limit(15)
        .to_list(15)
    )
    for log in audits:
        cid = str(log.get("clientId", ""))
        items.append(
            {
                "kind": "audit",
                "at": _feed_at(log.get("at")),
                "title": f"{log.get('action', 'update')} {log.get('resource', '')}",
                "clientId": cid,
                "clientName": client_names.get(cid, ""),
                "meta": serialize_doc(log.get("meta") or {}),
            }
        )

    items.sort(key=lambda x: x.get("at") or "", reverse=True)
    return items[:limit]
