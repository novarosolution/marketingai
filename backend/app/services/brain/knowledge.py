"""Knowledge CRUD, promotion/demotion, and storage."""

from __future__ import annotations

import logging
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.brain.embeddings import embed_text
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)


async def store_knowledge(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    question: str,
    answer: str,
    kind: str = "qa",
    task_type: str = "generic",
    client_id: str | None = None,
    quality: str = "pending",
    status: str = "approved",
    sources: list[dict] | None = None,
    tags: list[str] | None = None,
    verified: bool = False,
    pinned: bool = False,
    manual: bool = False,
    source_provider: str = "",
    source_model: str = "",
    source_mode: str = "",
    fresh_until=None,
    document_id: str | None = None,
    chunk_index: int | None = None,
    source_title: str = "",
    source_date: str | None = None,
    exclude_from_auto: bool = False,
) -> str:
    embedding = await embed_text(f"{question}\n{answer}")
    score = 1.0
    if quality in ("accepted", "edited"):
        score = 1.2
    if verified:
        score = max(score, 1.8)
    if pinned:
        score = max(score, 2.5)
    doc: dict[str, Any] = {
        "teamId": parse_object_id(team_id),
        "clientId": parse_object_id(client_id) if client_id else None,
        "kind": kind,
        "taskType": task_type,
        "question": question.strip(),
        "answer": answer.strip(),
        "quality": quality,
        "status": status,
        "embedding": embedding,
        "sources": sources or [],
        "reuseCount": 0,
        "score": score,
        "tags": tags or [],
        "verified": verified,
        "pinned": pinned,
        "manual": manual,
        "excludeFromAuto": exclude_from_auto,
        "sourceProvider": source_provider,
        "sourceModel": source_model,
        "sourceMode": source_mode,
        "editHistory": [],
        "lastUsedAt": None,
        "freshUntil": fresh_until,
        "documentId": parse_object_id(document_id) if document_id else None,
        "chunkIndex": chunk_index,
        "sourceTitle": source_title,
        "sourceDate": source_date,
        "createdAt": utc_now(),
        "updatedAt": utc_now(),
    }
    result = await db.brain_knowledge.insert_one(doc)
    return str(result.inserted_id)


async def record_brain_reuse(db: AsyncIOMotorDatabase, entry_id: str) -> None:
    await db.brain_knowledge.update_one(
        {"_id": parse_object_id(entry_id)},
        {
            "$inc": {"reuseCount": 1, "score": 0.05},
            "$set": {"updatedAt": utc_now(), "lastUsedAt": utc_now()},
        },
    )


async def update_knowledge_quality(
    db: AsyncIOMotorDatabase,
    entry_id: str,
    *,
    quality: str,
    answer: str | None = None,
) -> None:
    update: dict[str, Any] = {"quality": quality, "updatedAt": utc_now()}
    if quality == "accepted":
        update["score"] = 1.2
    elif quality == "edited":
        update["score"] = 1.5
    elif quality == "rejected":
        update["score"] = 0.1
        update["status"] = "deleted"
    if answer:
        doc = await db.brain_knowledge.find_one({"_id": parse_object_id(entry_id)})
        question = (doc or {}).get("question", "")
        update["answer"] = answer
        update["embedding"] = await embed_text(f"{question}\n{answer}")
    await db.brain_knowledge.update_one({"_id": parse_object_id(entry_id)}, {"$set": update})


async def list_knowledge(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    status: str | None = None,
    kind: str | None = None,
    limit: int = 50,
    skip: int = 0,
) -> list[dict]:
    filt: dict = {"teamId": parse_object_id(team_id), "status": {"$ne": "deleted"}}
    if status:
        filt["status"] = status
    if kind:
        filt["kind"] = kind
    cursor = db.brain_knowledge.find(filt).sort("updatedAt", -1).skip(skip).limit(limit)
    rows = await cursor.to_list(limit)
    for r in rows:
        r["_id"] = str(r["_id"])
        r.pop("embedding", None)
    return rows


async def delete_knowledge(db: AsyncIOMotorDatabase, entry_id: str) -> None:
    await db.brain_knowledge.update_one(
        {"_id": parse_object_id(entry_id)},
        {"$set": {"status": "deleted", "updatedAt": utc_now()}},
    )


async def seed_marketing_knowledge(db: AsyncIOMotorDatabase, team_id) -> int:
    """Index built-in marketing best practices (idempotent per team)."""
    from app.services.brain.marketing_kb import MARKETING_KB_ENTRIES

    team_oid = parse_object_id(team_id)
    existing = await db.brain_knowledge.count_documents({"teamId": team_oid, "kind": "marketing"})
    if existing >= len(MARKETING_KB_ENTRIES):
        return 0
    added = 0
    for entry in MARKETING_KB_ENTRIES:
        dup = await db.brain_knowledge.find_one(
            {"teamId": team_oid, "kind": "marketing", "question": entry["question"]}
        )
        if dup:
            continue
        await store_knowledge(
            db,
            team_id=team_id,
            question=entry["question"],
            answer=entry["answer"],
            kind="marketing",
            task_type=entry.get("taskType", "generic"),
            quality="accepted",
            tags=entry.get("tags", []),
        )
        added += 1
    return added
