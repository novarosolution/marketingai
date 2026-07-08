"""Self-introspection — Brain stats, memory summaries, client knowledge."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.brain.admin import dashboard_stats
from app.services.brain.interactions import acceptance_rates, brain_stats
from app.services.client_access import client_ids_for_user
from app.services.memory.store import COLLECTION as MEMORY_COLL, _coll as memory_coll
from app.utils.crud import parse_object_id


async def get_brain_self_stats(db: AsyncIOMotorDatabase, team_id) -> dict[str, Any]:
    """Brain knowledge stats + recent entries + confidence gaps."""
    base = await brain_stats(db, team_id)
    dash = await dashboard_stats(db, team_id)
    team_oid = parse_object_id(team_id)
    now = utc_now()
    week_ago = now - timedelta(days=7)

    recent = await db.brain_knowledge.find(
        {"teamId": team_oid, "status": {"$ne": "deleted"}, "createdAt": {"$gte": week_ago}},
    ).sort("createdAt", -1).limit(8).to_list(8)

    recent_entries = [
        {
            "id": str(d["_id"]),
            "question": (d.get("question") or "")[:120],
            "kind": d.get("kind", "qa"),
            "taskType": d.get("taskType", "generic"),
            "createdAt": d.get("createdAt").isoformat() if d.get("createdAt") else "",
        }
        for d in recent
    ]

    rates = await acceptance_rates(db, team_id)
    strong = [r for r in rates if r.get("acceptanceRate", 0) >= 0.7][:5]
    weak = [r for r in rates if r.get("acceptanceRate", 0) < 0.5 and r.get("total", 0) >= 3][:5]

    return {
        **base,
        "topicsCovered": dash.get("coverageByTask", []),
        "recentLearned": recent_entries,
        "recentLearnedCount": len(recent_entries),
        "lowConfidenceGaps": dash.get("lowConfidenceGaps", []),
        "staleWebEntries": dash.get("staleWebEntries", 0),
        "needsReview": dash.get("needsReview", 0),
        "strongAreas": [{"feature": r["feature"], "acceptanceRate": r["acceptanceRate"]} for r in strong],
        "weakAreas": [{"feature": r["feature"], "acceptanceRate": r["acceptanceRate"]} for r in weak],
        "estimatedSavingsInr": dash.get("estimatedSavingsInr", 0),
    }


async def get_memory_self_summary(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    client_id: str | None = None,
) -> dict[str, Any]:
    """Memory counts and recent entries — scoped to user RBAC."""
    team_oid = parse_object_id(team_id)
    user_oid = parse_object_id(user_id)
    coll = memory_coll(db)

    base_filt: dict = {"teamId": team_oid, "status": "active"}
    agency_count = await coll.count_documents({**base_filt, "scope": "agency"})
    user_count = await coll.count_documents({**base_filt, "scope": "user", "userId": user_oid})

    client_counts: list[dict] = []
    allowed = await client_ids_for_user(db, {"_id": user_oid, "teamId": team_oid})
    for cid in allowed[:20]:
        cnt = await coll.count_documents({**base_filt, "scope": "client", "clientId": cid})
        if cnt:
            doc = await db.clients.find_one({"_id": cid}, projection={"name": 1})
            client_counts.append({"clientId": str(cid), "clientName": doc.get("name", ""), "count": cnt})

    filt = {**base_filt, "$or": [{"scope": "agency"}, {"scope": "user", "userId": user_oid}]}
    if client_id:
        cid = parse_object_id(client_id)
        if cid in allowed:
            filt = {**base_filt, "scope": "client", "clientId": cid}

    recent = await coll.find(filt).sort("updatedAt", -1).limit(6).to_list(6)
    recent_items = [
        {
            "id": str(d["_id"]),
            "scope": d.get("scope"),
            "content": (d.get("content") or "")[:200],
            "importance": d.get("importance"),
            "source": d.get("source"),
        }
        for d in recent
    ]

    return {
        "agencyMemories": agency_count,
        "userMemories": user_count,
        "clientMemoryCounts": client_counts,
        "totalActive": agency_count + user_count + sum(c["count"] for c in client_counts),
        "recentMemories": recent_items,
        "collection": MEMORY_COLL,
    }


async def get_client_knowledge_summary(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    client_id: str,
) -> dict[str, Any]:
    """What Novaro knows about a specific client — memory, Brain, profile."""
    allowed = await client_ids_for_user(db, {"_id": parse_object_id(user_id), "teamId": parse_object_id(team_id)})
    cid = parse_object_id(client_id)
    if cid not in allowed:
        return {"error": "Client not in your scope", "clientId": client_id}

    client = await db.clients.find_one({"_id": cid}, projection={"name": 1, "industry": 1, "status": 1})
    if not client:
        return {"error": "Client not found", "clientId": client_id}

    team_oid = parse_object_id(team_id)
    mem_summary = await get_memory_self_summary(db, team_id=team_id, user_id=user_id, client_id=client_id)

    brain_count = await db.brain_knowledge.count_documents(
        {"teamId": team_oid, "clientId": cid, "status": {"$ne": "deleted"}}
    )
    brain_recent = await db.brain_knowledge.find(
        {"teamId": team_oid, "clientId": cid, "status": {"$ne": "deleted"}},
    ).sort("updatedAt", -1).limit(5).to_list(5)
    brain_items = [
        {"question": (d.get("question") or "")[:100], "kind": d.get("kind"), "taskType": d.get("taskType")}
        for d in brain_recent
    ]

    brand = await db.brand_kits.find_one({"clientId": cid})
    brand_summary = ""
    if brand:
        brand_summary = f"Voice: {brand.get('voice', '')[:120]}".strip()

    return {
        "clientId": str(cid),
        "clientName": client.get("name"),
        "industry": client.get("industry"),
        "status": client.get("status"),
        "memoryItems": mem_summary.get("recentMemories", []),
        "memoryCount": len(mem_summary.get("recentMemories", [])),
        "brainKnowledgeEntries": brain_count,
        "brainRecent": brain_items,
        "brandProfile": brand_summary or "No brand kit on file",
    }


def get_training_loop_info() -> dict[str, Any]:
    """Accurate description of how Novaro gets smarter."""
    return {
        "summary": "Novaro learns from your feedback and documents — not by retraining foundation models.",
        "steps": [
            {
                "action": "Give feedback",
                "detail": "Accept, edit, or reject AI outputs — feedback updates Brain knowledge quality scores.",
            },
            {
                "action": "Ingest documents",
                "detail": "Upload PDFs/DOCX to Brain — chunked into searchable knowledge entries.",
            },
            {
                "action": "Curate Brain",
                "detail": "Review, pin, or delete knowledge entries — low-confidence gaps show where external AI was used.",
            },
            {
                "action": "Save memories",
                "detail": "Tell Novaro to remember preferences — stored in ai_memories (agency/user/client scope).",
            },
            {
                "action": "Approve good drafts",
                "detail": "Approved proposals reinforce what works for each client.",
            },
        ],
        "doesNotDo": [
            "Fine-tune or retrain Claude/GPT/Gemini weights",
            "Learn from other teams' data",
            "Auto-apply changes without your review",
        ],
    }
