"""Cross-entity search for command palette and header search."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.routers.clients import _client_query_for_user
from app.utils.crud import parse_object_id


async def global_search(
    db: AsyncIOMotorDatabase,
    user: dict,
    q: str,
    *,
    client_id: str | None = None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Return grouped search hits for contacts, deals, clients, campaigns, content."""
    term = q.strip()
    if len(term) < 2:
        return []

    regex = {"$regex": term, "$options": "i"}
    cap = min(max(limit, 1), 10)
    groups: list[dict[str, Any]] = []

    if client_id:
        client_oid = parse_object_id(client_id, "clientId")
        base = {"clientId": client_oid}

        contacts = await db.contacts.find(
            {
                **base,
                "$or": [
                    {"name": regex},
                    {"email": regex},
                    {"phone": regex},
                    {"whatsapp": regex},
                ],
            }
        ).limit(cap).to_list(cap)
        if contacts:
            groups.append(
                {
                    "id": "contacts",
                    "label": "Contacts",
                    "items": [
                        {
                            "id": str(c["_id"]),
                            "label": c.get("name") or "Contact",
                            "subtitle": c.get("email") or c.get("phone") or "",
                            "href": f"/contacts?contactId={c['_id']}",
                        }
                        for c in contacts
                    ],
                }
            )

        deals = await db.deals.find({**base, "title": regex}).limit(cap).to_list(cap)
        if deals:
            groups.append(
                {
                    "id": "deals",
                    "label": "Deals",
                    "items": [
                        {
                            "id": str(d["_id"]),
                            "label": d.get("title") or "Deal",
                            "subtitle": f"₹{int(d.get('value') or 0):,}" if d.get("value") else "",
                            "href": f"/deals?dealId={d['_id']}",
                        }
                        for d in deals
                    ],
                }
            )

        campaigns = await db.campaigns.find({**base, "name": regex}).limit(cap).to_list(cap)
        if campaigns:
            groups.append(
                {
                    "id": "campaigns",
                    "label": "Campaigns",
                    "items": [
                        {
                            "id": str(c["_id"]),
                            "label": c.get("name") or "Campaign",
                            "subtitle": (c.get("status") or "draft").capitalize(),
                            "href": "/campaigns",
                        }
                        for c in campaigns
                    ],
                }
            )

        content = await db.content.find(
            {
                **base,
                "$or": [
                    {"caption": regex},
                    {"idea": regex},
                ],
            }
        ).limit(cap).to_list(cap)
        if content:
            groups.append(
                {
                    "id": "content",
                    "label": "Content",
                    "items": [
                        {
                            "id": str(p["_id"]),
                            "label": (p.get("caption") or p.get("idea") or "Post")[:80],
                            "subtitle": f"{p.get('platform', '').upper()} · {p.get('status', '')}",
                            "href": "/content",
                        }
                        for p in content
                    ],
                }
            )

    client_query = await _client_query_for_user(db, user)
    client_query["name"] = regex
    clients = await db.clients.find(client_query).limit(cap).to_list(cap)
    if clients:
        groups.append(
            {
                "id": "clients",
                "label": "Clients",
                "items": [
                    {
                        "id": str(c["_id"]),
                        "label": c.get("name") or "Client",
                        "subtitle": c.get("industry") or "",
                        "href": "/clients",
                        "meta": {"clientId": str(c["_id"])},
                    }
                    for c in clients
                ],
            }
        )

    return groups
