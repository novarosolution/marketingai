"""Novaro Brain admin — list, search, curate, dashboard, settings."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings
from app.models.common import utc_now
from app.services.brain.embeddings import embed_text
from app.services.brain.knowledge import delete_knowledge, store_knowledge
from app.services.brain.search import search_brain
from app.services.brain.web_research import search_web_and_cache
from app.utils.crud import parse_object_id

SORT_MAP = {
    "reuse": ("reuseCount", -1),
    "rating": ("score", -1),
    "confidence": ("score", -1),
    "recency": ("updatedAt", -1),
    "-reuse": ("reuseCount", -1),
    "-rating": ("score", -1),
    "-confidence": ("score", -1),
    "-recency": ("updatedAt", -1),
    "reuse_asc": ("reuseCount", 1),
    "recency_asc": ("updatedAt", 1),
}

DEFAULT_AUTO_FEATURES = [
    "generic",
    "caption",
    "social",
    "email",
    "seo",
    "ads",
    "chat",
    "personal_chat",
    "content",
    "translate",
    "summarize",
]

QUALITY_LABELS = {
    "accepted": "good",
    "edited": "corrected",
    "rejected": "bad",
    "pending": "pending",
}

KIND_LABELS = {
    "qa": "Q&A",
    "web": "web",
    "marketing": "template",
    "brand": "manual",
}


def _kind_label(kind: str) -> str:
    return KIND_LABELS.get(kind, kind)


def _quality_label(quality: str) -> str:
    return QUALITY_LABELS.get(quality, quality)


def _serialize_entry(doc: dict, *, match_score: float | None = None, client_name: str | None = None) -> dict:
    oid = doc.get("_id")
    client_id = doc.get("clientId")
    fresh_until = doc.get("freshUntil")
    now = utc_now()
    stale = bool(fresh_until and fresh_until < now)
    return {
        "_id": str(oid),
        "question": doc.get("question", ""),
        "answerPreview": (doc.get("answer", "") or "")[:160],
        "answer": doc.get("answer", ""),
        "kind": doc.get("kind", "qa"),
        "kindLabel": _kind_label(doc.get("kind", "qa")),
        "taskType": doc.get("taskType", "generic"),
        "clientId": str(client_id) if client_id else None,
        "clientName": client_name,
        "sourceProvider": doc.get("sourceProvider") or "",
        "sourceModel": doc.get("sourceModel") or "",
        "sourceMode": doc.get("sourceMode") or "",
        "quality": doc.get("quality", "pending"),
        "qualityLabel": _quality_label(doc.get("quality", "pending")),
        "status": doc.get("status", "approved"),
        "confidence": match_score if match_score is not None else float(doc.get("score", 0)),
        "reuseCount": int(doc.get("reuseCount", 0)),
        "rating": float(doc.get("score", 1.0)),
        "pinned": bool(doc.get("pinned")),
        "verified": bool(doc.get("verified")),
        "excludeFromAuto": bool(doc.get("excludeFromAuto")),
        "needsReview": doc.get("quality") == "pending" or doc.get("status") == "pending",
        "stale": stale,
        "freshUntil": fresh_until.isoformat() if fresh_until else None,
        "sources": doc.get("sources") or [],
        "tags": doc.get("tags") or [],
        "lastUsedAt": doc.get("lastUsedAt"),
        "createdAt": doc.get("createdAt"),
        "updatedAt": doc.get("updatedAt"),
    }


async def _client_names(db: AsyncIOMotorDatabase, team_id) -> dict[str, str]:
    team_oid = parse_object_id(team_id)
    cursor = db.clients.find({"teamId": team_oid})
    rows = await cursor.to_list(500)
    return {str(r["_id"]): r.get("name", "Client") for r in rows}


async def query_knowledge(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    q: str | None = None,
    search_mode: Literal["keyword", "semantic"] = "keyword",
    kind: str | None = None,
    client_id: str | None = None,
    quality: str | None = None,
    provider: str | None = None,
    needs_review: bool = False,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    min_reuse: int = 0,
    sort: str = "-recency",
    page: int = 1,
    page_size: int = 30,
) -> dict[str, Any]:
    team_oid = parse_object_id(team_id)
    names = await _client_names(db, team_id)
    match_scores: dict[str, float] = {}
    and_parts: list[dict] = []

    if q and search_mode == "semantic":
        matches = await search_brain(db, team_id=team_id, query=q, limit=100, min_score=0.3)
        if not matches:
            return {"items": [], "total": 0, "page": page, "pageSize": page_size}
        ids = [parse_object_id(m.entry_id) for m in matches]
        match_scores = {m.entry_id: m.score for m in matches}
        filt: dict[str, Any] = {"_id": {"$in": ids}, "teamId": team_oid, "status": {"$ne": "deleted"}}
    else:
        filt = {"teamId": team_oid, "status": {"$ne": "deleted"}}
        if q:
            pattern = re.escape(q.strip())
            and_parts.append(
                {
                    "$or": [
                        {"question": {"$regex": pattern, "$options": "i"}},
                        {"answer": {"$regex": pattern, "$options": "i"}},
                        {"tags": {"$regex": pattern, "$options": "i"}},
                    ]
                }
            )

    if kind:
        filt["kind"] = kind
    if client_id == "global":
        filt["clientId"] = None
    elif client_id:
        filt["clientId"] = parse_object_id(client_id)
    if quality:
        filt["quality"] = quality
    if provider:
        filt["sourceProvider"] = provider
    if needs_review:
        review_clause = {"$or": [{"quality": "pending"}, {"status": "pending"}]}
        if search_mode == "keyword":
            and_parts.append(review_clause)
        else:
            filt.setdefault("$and", []).append(review_clause)
    if and_parts:
        filt["$and"] = and_parts
    if date_from or date_to:
        date_filt: dict = {}
        if date_from:
            date_filt["$gte"] = date_from
        if date_to:
            date_filt["$lte"] = date_to
        filt["createdAt"] = date_filt
    if min_reuse > 0:
        filt["reuseCount"] = {"$gte": min_reuse}

    sort_field, sort_dir = SORT_MAP.get(sort, ("updatedAt", -1))
    skip = (page - 1) * page_size

    if q and search_mode == "semantic":
        total = await db.brain_knowledge.count_documents(filt)
        cursor = db.brain_knowledge.find(filt).skip(0).limit(500)
        docs = await cursor.to_list(500)
        docs.sort(key=lambda d: match_scores.get(str(d["_id"]), 0), reverse=True)
        docs = docs[skip : skip + page_size]
    else:
        total = await db.brain_knowledge.count_documents(filt)
        cursor = (
            db.brain_knowledge.find(filt)
            .sort(sort_field, sort_dir)
            .skip(skip)
            .limit(page_size)
        )
        docs = await cursor.to_list(page_size)

    items = [
        _serialize_entry(
            d,
            match_score=match_scores.get(str(d["_id"])),
            client_name=names.get(str(d.get("clientId"))) if d.get("clientId") else "Global",
        )
        for d in docs
    ]
    return {"items": items, "total": total, "page": page, "pageSize": page_size}


async def get_entry_detail(db: AsyncIOMotorDatabase, *, team_id, entry_id: str) -> dict[str, Any]:
    doc = await db.brain_knowledge.find_one(
        {"_id": parse_object_id(entry_id), "teamId": parse_object_id(team_id)}
    )
    if not doc:
        return {}
    names = await _client_names(db, team_id)
    base = _serialize_entry(
        doc,
        client_name=names.get(str(doc.get("clientId"))) if doc.get("clientId") else "Global",
    )
    reuses = await db.brain_interactions.find(
        {"teamId": parse_object_id(team_id), "knowledgeId": parse_object_id(entry_id)}
    ).sort("createdAt", -1).limit(20).to_list(20)
    base["editHistory"] = doc.get("editHistory") or []
    base["reuses"] = [
        {
            "interactionId": str(r["_id"]),
            "feature": r.get("feature"),
            "prompt": (r.get("prompt") or "")[:120],
            "route": r.get("route"),
            "createdAt": r.get("createdAt"),
        }
        for r in reuses
    ]
    return base


async def edit_entry(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    entry_id: str,
    user_id,
    answer: str | None = None,
    question: str | None = None,
    verified: bool | None = None,
    pinned: bool | None = None,
    exclude_from_auto: bool | None = None,
    quality: str | None = None,
    note: str = "",
) -> dict[str, Any]:
    doc = await db.brain_knowledge.find_one(
        {"_id": parse_object_id(entry_id), "teamId": parse_object_id(team_id)}
    )
    if not doc:
        return {}

    update: dict[str, Any] = {"updatedAt": utc_now()}
    history = list(doc.get("editHistory") or [])

    if answer is not None and answer.strip() != doc.get("answer", ""):
        history.append(
            {
                "previousAnswer": doc.get("answer", ""),
                "editedAt": utc_now(),
                "editedBy": str(user_id) if user_id else "",
                "note": note,
            }
        )
        update["answer"] = answer.strip()
        q = question or doc.get("question", "")
        update["embedding"] = await embed_text(f"{q}\n{answer.strip()}")
        update["quality"] = "edited"
        update["verified"] = True
        update["score"] = max(float(doc.get("score", 1)), 2.0)
        update["editHistory"] = history[-20:]

    if question is not None:
        update["question"] = question.strip()
        ans = update.get("answer") or doc.get("answer", "")
        update["embedding"] = await embed_text(f"{question.strip()}\n{ans}")

    if verified is not None:
        update["verified"] = verified
        if verified:
            update["quality"] = "accepted"
            update["score"] = max(float(doc.get("score", 1)), 1.8)
    if pinned is not None:
        update["pinned"] = pinned
        if pinned:
            update["score"] = max(float(doc.get("score", 1)), 2.5)
    if exclude_from_auto is not None:
        update["excludeFromAuto"] = exclude_from_auto
    if quality is not None:
        update["quality"] = quality

    await db.brain_knowledge.update_one({"_id": parse_object_id(entry_id)}, {"$set": update})
    return await get_entry_detail(db, team_id=team_id, entry_id=entry_id)


async def bulk_action(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    entry_ids: list[str],
    action: str,
    user_id=None,
    client_id: str | None = None,
) -> dict[str, int]:
    count = 0
    for eid in entry_ids:
        if action == "delete":
            await delete_knowledge(db, eid)
            count += 1
        elif action == "approve":
            await db.brain_knowledge.update_one(
                {"_id": parse_object_id(eid), "teamId": parse_object_id(team_id)},
                {"$set": {"quality": "accepted", "status": "approved", "verified": True, "updatedAt": utc_now()}},
            )
            count += 1
        elif action == "re_embed":
            doc = await db.brain_knowledge.find_one({"_id": parse_object_id(eid)})
            if doc:
                emb = await embed_text(f"{doc.get('question', '')}\n{doc.get('answer', '')}")
                await db.brain_knowledge.update_one(
                    {"_id": parse_object_id(eid)},
                    {"$set": {"embedding": emb, "updatedAt": utc_now()}},
                )
                count += 1
        elif action == "set_scope" and client_id is not None:
            cid = parse_object_id(client_id) if client_id != "global" else None
            await db.brain_knowledge.update_one(
                {"_id": parse_object_id(eid), "teamId": parse_object_id(team_id)},
                {"$set": {"clientId": cid, "updatedAt": utc_now()}},
            )
            count += 1
    return {"updated": count}


async def find_conflicts(db: AsyncIOMotorDatabase, *, team_id, limit: int = 10) -> list[dict]:
    """Surface near-duplicate questions via embedding similarity."""
    team_oid = parse_object_id(team_id)
    docs = await db.brain_knowledge.find(
        {"teamId": team_oid, "status": {"$ne": "deleted"}, "quality": {"$in": ["accepted", "edited", "pending"]}}
    ).limit(150).to_list(150)

    from app.services.brain.embeddings import cosine_similarity

    pairs: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for i, a in enumerate(docs):
        emb_a = a.get("embedding") or []
        if not emb_a:
            continue
        for b in docs[i + 1 :]:
            emb_b = b.get("embedding") or []
            if not emb_b:
                continue
            score = cosine_similarity(emb_a, emb_b)
            if score >= 0.82 and a.get("answer", "").strip() != b.get("answer", "").strip():
                key = tuple(sorted([str(a["_id"]), str(b["_id"])]))
                if key in seen:
                    continue
                seen.add(key)
                pairs.append(
                    {
                        "score": round(score, 3),
                        "entryA": _serialize_entry(a),
                        "entryB": _serialize_entry(b),
                    }
                )
    pairs.sort(key=lambda p: p["score"], reverse=True)
    return pairs[:limit]


async def merge_entries(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    keep_id: str,
    merge_id: str,
    user_id,
) -> dict[str, Any]:
    keep = await db.brain_knowledge.find_one({"_id": parse_object_id(keep_id), "teamId": parse_object_id(team_id)})
    merge = await db.brain_knowledge.find_one({"_id": parse_object_id(merge_id), "teamId": parse_object_id(team_id)})
    if not keep or not merge:
        return {}
    await delete_knowledge(db, merge_id)
    return await get_entry_detail(db, team_id=team_id, entry_id=keep_id)


async def refresh_web_entry(db: AsyncIOMotorDatabase, *, team_id, entry_id: str) -> dict[str, Any]:
    doc = await db.brain_knowledge.find_one(
        {"_id": parse_object_id(entry_id), "teamId": parse_object_id(team_id), "kind": "web"}
    )
    if not doc:
        return {}
    block = await search_web_and_cache(db, team_id=team_id, query=doc.get("question", ""))
    if block:
        await db.brain_knowledge.update_one(
            {"_id": parse_object_id(entry_id)},
            {
                "$set": {
                    "answer": block,
                    "embedding": await embed_text(f"{doc.get('question', '')}\n{block}"),
                    "freshUntil": utc_now() + timedelta(days=7),
                    "updatedAt": utc_now(),
                    "quality": "accepted",
                }
            },
        )
    return await get_entry_detail(db, team_id=team_id, entry_id=entry_id)


async def import_text_knowledge(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    text: str,
    client_id: str | None = None,
    kind: str = "brand",
    task_type: str = "generic",
) -> int:
    """Parse pasted/uploaded text into Q&A chunks."""
    chunks = [c.strip() for c in re.split(r"\n{2,}", text.strip()) if c.strip()]
    added = 0
    for chunk in chunks:
        if "?" in chunk[:200]:
            parts = chunk.split("?", 1)
            question = parts[0].strip() + "?"
            answer = parts[1].strip() if len(parts) > 1 else chunk
        elif ":" in chunk[:120]:
            question, answer = chunk.split(":", 1)
            question = question.strip()
            answer = answer.strip()
        else:
            question = chunk[:120].strip()
            answer = chunk
        if len(question) < 5:
            continue
        await store_knowledge(
            db,
            team_id=team_id,
            client_id=client_id if client_id and client_id != "global" else None,
            question=question,
            answer=answer,
            kind=kind,
            task_type=task_type,
            quality="accepted",
            verified=True,
            manual=True,
        )
        added += 1
    return added


async def dashboard_stats(db: AsyncIOMotorDatabase, team_id) -> dict[str, Any]:
    from app.services.brain.interactions import brain_stats, acceptance_rates

    base = await brain_stats(db, team_id)
    team_oid = parse_object_id(team_id)
    now = utc_now()
    month_ago = now - timedelta(days=30)

    trend: list[dict] = []
    for days_back in range(13, -1, -1):
        day_start = (now - timedelta(days=days_back)).replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        total_day = await db.brain_interactions.count_documents(
            {"teamId": team_oid, "createdAt": {"$gte": day_start, "$lt": day_end}}
        )
        brain_day = await db.brain_interactions.count_documents(
            {"teamId": team_oid, "route": "brain", "createdAt": {"$gte": day_start, "$lt": day_end}}
        )
        pct = round(brain_day / total_day * 100, 1) if total_day else 0
        trend.append({"date": day_start.date().isoformat(), "brainPct": pct, "total": total_day})

    coverage: list[dict] = []
    pipeline = [
        {"$match": {"teamId": team_oid, "status": {"$ne": "deleted"}}},
        {"$group": {"_id": "$taskType", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 12},
    ]
    try:
        coverage = await db.brain_knowledge.aggregate(pipeline).to_list(12)
    except Exception:
        pass
    coverage = [{"taskType": c.get("_id") or "generic", "count": c.get("count", 0)} for c in coverage]

    gaps: list[dict] = []
    gap_pipeline = [
        {"$match": {"teamId": team_oid, "createdAt": {"$gte": month_ago}, "route": {"$ne": "brain"}}},
        {"$group": {"_id": "$feature", "escalations": {"$sum": 1}}},
        {"$sort": {"escalations": -1}},
        {"$limit": 8},
    ]
    try:
        gap_rows = await db.brain_interactions.aggregate(gap_pipeline).to_list(8)
        gaps = [{"feature": g.get("_id") or "generic", "escalations": g.get("escalations", 0)} for g in gap_rows]
    except Exception:
        pass

    stale_web = await db.brain_knowledge.count_documents(
        {
            "teamId": team_oid,
            "kind": "web",
            "status": {"$ne": "deleted"},
            "$or": [{"freshUntil": {"$lt": now}}, {"freshUntil": None}],
        }
    )
    needs_review = await db.brain_knowledge.count_documents(
        {"teamId": team_oid, "status": {"$ne": "deleted"}, "$or": [{"quality": "pending"}, {"status": "pending"}]}
    )

    est_savings_inr = round(base.get("externalCallsSaved", 0) * 0.45, 2)
    acceptance = await acceptance_rates(db, team_id)

    return {
        **base,
        "trend": trend,
        "coverageByTask": coverage,
        "lowConfidenceGaps": gaps,
        "staleWebEntries": stale_web,
        "needsReview": needs_review,
        "estimatedSavingsInr": est_savings_inr,
        "avgConfidence": base.get("avgConfidence", 0),
        "acceptanceRates": acceptance[:12],
    }


async def get_brain_settings(db: AsyncIOMotorDatabase, team_id) -> dict[str, Any]:
    team = await db.teams.find_one({"_id": parse_object_id(team_id)})
    raw = (team or {}).get("brainSettings") or {}
    return {
        "confidenceThreshold": raw.get("confidenceThreshold", settings.brain_confidence_threshold),
        "autoAnswerFeatures": raw.get("autoAnswerFeatures") or DEFAULT_AUTO_FEATURES,
        "brainEnabled": settings.brain_enabled,
    }


async def update_brain_settings(db: AsyncIOMotorDatabase, team_id, payload: dict) -> dict[str, Any]:
    current = await get_brain_settings(db, team_id)
    if payload.get("confidenceThreshold") is not None:
        current["confidenceThreshold"] = float(payload["confidenceThreshold"])
    if payload.get("autoAnswerFeatures") is not None:
        current["autoAnswerFeatures"] = list(payload["autoAnswerFeatures"])
    await db.teams.update_one(
        {"_id": parse_object_id(team_id)},
        {"$set": {"brainSettings": current, "updatedAt": utc_now()}},
    )
    return current


async def resolve_team_threshold(db: AsyncIOMotorDatabase, team_id) -> float:
    s = await get_brain_settings(db, team_id)
    return float(s.get("confidenceThreshold", settings.brain_confidence_threshold))


async def feature_allows_brain(db: AsyncIOMotorDatabase, team_id, feature: str) -> bool:
    s = await get_brain_settings(db, team_id)
    allowed = s.get("autoAnswerFeatures") or DEFAULT_AUTO_FEATURES
    return feature in allowed or "generic" in allowed and feature not in ("strategy", "analyze")
