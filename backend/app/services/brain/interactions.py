"""Interaction logging — every AI request + user feedback."""

from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.brain.knowledge import store_knowledge, update_knowledge_quality
from app.services.brain.analytics import SAVINGS_INR_PER_BRAIN_HIT
from app.utils.crud import parse_object_id


async def log_interaction(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    feature: str,
    prompt: str,
    response: str,
    route: str,
    provider: str,
    model: str = "",
    mode: str = "",
    latency_ms: int = 0,
    client_id: str | None = None,
    user_id=None,
    brain_confidence: float | None = None,
    brain_sources: list[dict] | None = None,
    knowledge_id: str | None = None,
    external_call: bool = True,
    prompt_version_id: str | None = None,
    prompt_ab_test_id: str | None = None,
    prompt_ab_variant: str | None = None,
) -> str:
    doc: dict[str, Any] = {
        "teamId": parse_object_id(team_id),
        "clientId": parse_object_id(client_id) if client_id else None,
        "userId": user_id,
        "feature": feature,
        "prompt": prompt,
        "response": response,
        "editedResponse": "",
        "originalResponse": response,
        "userAction": "none",
        "route": route,
        "provider": provider,
        "model": model,
        "mode": mode,
        "latencyMs": latency_ms,
        "brainConfidence": brain_confidence,
        "brainSources": brain_sources or [],
        "knowledgeId": parse_object_id(knowledge_id) if knowledge_id else None,
        "externalCall": external_call,
        "rejectReason": "",
        "starRating": None,
        "promptVersionId": parse_object_id(prompt_version_id) if prompt_version_id else None,
        "promptAbTestId": parse_object_id(prompt_ab_test_id) if prompt_ab_test_id else None,
        "promptAbVariant": prompt_ab_variant or "",
        "createdAt": utc_now(),
    }
    result = await db.brain_interactions.insert_one(doc)
    return str(result.inserted_id)


async def ensure_trace_interaction(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    feature: str,
    prompt: str,
    response: str,
    trace: dict[str, Any],
    client_id: str | None = None,
    user_id=None,
) -> dict[str, Any]:
    """Attach brainInteractionId to trace if missing (non-brain cascade paths)."""
    if trace.get("brainInteractionId"):
        return trace
    route = "brain" if trace.get("mode") == "brain" else trace.get("brainRoute", "premium")
    iid = await log_interaction(
        db,
        team_id=team_id,
        feature=feature,
        prompt=prompt,
        response=response,
        route=route,
        provider=trace.get("finalProvider", "unknown"),
        model=trace.get("finalModel", ""),
        mode=trace.get("mode", ""),
        latency_ms=int(trace.get("latencyMs", 0)),
        client_id=client_id,
        user_id=user_id,
        brain_confidence=trace.get("brainConfidence"),
        brain_sources=trace.get("brainSources"),
        knowledge_id=trace.get("brainKnowledgeId"),
        external_call=trace.get("externalCall", True),
        prompt_version_id=trace.get("promptVersionId"),
        prompt_ab_test_id=trace.get("promptAbTestId"),
        prompt_ab_variant=trace.get("promptAbVariant"),
    )
    return {**trace, "brainInteractionId": iid}


async def resolve_interaction_id(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    interaction_id: str | None,
    prompt: str | None,
    response: str | None,
    feature: str | None,
    client_id: str | None,
    provider: str | None,
    model: str | None,
    mode: str | None,
    knowledge_id: str | None,
    user_id=None,
) -> str | None:
    if interaction_id:
        return interaction_id
    if not (prompt and response and feature):
        return None
    iid = await log_interaction(
        db,
        team_id=team_id,
        feature=feature,
        prompt=prompt,
        response=response,
        route="premium",
        provider=provider or "unknown",
        model=model or "",
        mode=mode or "",
        client_id=client_id,
        user_id=user_id,
        knowledge_id=knowledge_id,
    )
    return iid


async def apply_feedback(
    db: AsyncIOMotorDatabase,
    *,
    interaction_id: str,
    action: str,
    edited_response: str | None = None,
    reject_reason: str | None = None,
    star_rating: int | None = None,
) -> dict[str, Any]:
    interaction = await db.brain_interactions.find_one({"_id": parse_object_id(interaction_id)})
    if not interaction:
        return {"ok": False}

    original = interaction.get("originalResponse") or interaction.get("response", "")
    preferred = edited_response or interaction.get("response", "")

    if action == "accepted":
        quality = "accepted"
    elif action == "edited":
        quality = "edited"
        preferred = edited_response or preferred
    elif action in ("rejected", "discarded"):
        quality = "rejected"
    else:
        quality = "pending"

    update: dict[str, Any] = {
        "userAction": action,
        "editedResponse": edited_response or "",
        "rejectReason": reject_reason or "",
        "updatedAt": utc_now(),
    }
    if star_rating is not None:
        update["starRating"] = star_rating
    if action == "edited" and edited_response:
        update["originalResponse"] = original
        update["response"] = edited_response

    await db.brain_interactions.update_one({"_id": parse_object_id(interaction_id)}, {"$set": update})

    kid = interaction.get("knowledgeId")
    feature = interaction.get("feature", "generic")
    provider = interaction.get("provider", "unknown")

    if action in ("rejected", "discarded") and kid:
        await update_knowledge_quality(db, str(kid), quality="rejected")
    elif action == "edited" and preferred:
        if kid:
            await update_knowledge_quality(db, str(kid), quality="edited", answer=preferred)
            existing = await db.brain_knowledge.find_one({"_id": parse_object_id(kid)})
            history = list((existing or {}).get("editHistory") or [])
            history.append(
                {
                    "previousAnswer": original,
                    "editedAt": utc_now(),
                    "note": "User inline feedback edit",
                }
            )
            await db.brain_knowledge.update_one(
                {"_id": parse_object_id(kid)},
                {
                    "$set": {
                        "editHistory": history[-20:],
                        "verified": True,
                        "score": 2.2,
                        "updatedAt": utc_now(),
                    }
                },
            )
        else:
            new_id = await store_knowledge(
                db,
                team_id=str(interaction["teamId"]),
                client_id=str(interaction["clientId"]) if interaction.get("clientId") else None,
                question=interaction.get("prompt", ""),
                answer=preferred,
                kind="qa",
                task_type=feature,
                quality="edited",
                verified=True,
                sources=interaction.get("brainSources") or [],
                source_provider=provider,
                source_model=interaction.get("model", ""),
                source_mode=interaction.get("mode", ""),
            )
            await db.brain_interactions.update_one(
                {"_id": parse_object_id(interaction_id)},
                {"$set": {"knowledgeId": parse_object_id(new_id)}},
            )
            kid = new_id
    elif action == "accepted" and preferred:
        if kid:
            await update_knowledge_quality(db, str(kid), quality="accepted")
            await db.brain_knowledge.update_one(
                {"_id": parse_object_id(kid)},
                {"$set": {"verified": True, "score": 1.8, "updatedAt": utc_now()}},
            )
        else:
            new_id = await store_knowledge(
                db,
                team_id=str(interaction["teamId"]),
                client_id=str(interaction["clientId"]) if interaction.get("clientId") else None,
                question=interaction.get("prompt", ""),
                answer=preferred,
                kind="qa",
                task_type=feature,
                quality="accepted",
                verified=True,
                sources=interaction.get("brainSources") or [],
                source_provider=provider,
                source_model=interaction.get("model", ""),
                source_mode=interaction.get("mode", ""),
            )
            await db.brain_interactions.update_one(
                {"_id": parse_object_id(interaction_id)},
                {"$set": {"knowledgeId": parse_object_id(new_id)}},
            )
            kid = new_id

    return {
        "ok": True,
        "interactionId": interaction_id,
        "knowledgeId": str(kid) if kid else None,
        "quality": quality,
    }


def reorder_providers_by_acceptance(
    base_order: list[str],
    rates: list[dict[str, Any]],
    feature: str,
    *,
    min_samples: int = 3,
) -> list[str]:
    """Prefer providers with higher acceptance when Auto routing is selected."""
    by_provider: dict[str, float] = {}
    for row in rates:
        if row.get("feature") != feature:
            continue
        if int(row.get("total", 0)) < min_samples:
            continue
        by_provider[row.get("provider") or ""] = float(row.get("acceptanceRate", 0))
    if not by_provider:
        return list(base_order)
    ranked = sorted(base_order, key=lambda p: by_provider.get(p, 0.5), reverse=True)
    seen: set[str] = set()
    out: list[str] = []
    for p in ranked:
        if p not in seen:
            out.append(p)
            seen.add(p)
    for p in base_order:
        if p not in seen:
            out.append(p)
            seen.add(p)
    return out


async def acceptance_rates(db: AsyncIOMotorDatabase, team_id) -> list[dict[str, Any]]:
    team_oid = parse_object_id(team_id)
    pipeline = [
        {
            "$match": {
                "teamId": team_oid,
                "userAction": {"$in": ["accepted", "edited", "rejected", "discarded"]},
            }
        },
        {
            "$group": {
                "_id": {"feature": "$feature", "provider": "$provider", "model": "$model"},
                "accepted": {
                    "$sum": {"$cond": [{"$in": ["$userAction", ["accepted", "edited"]]}, 1, 0]}
                },
                "rejected": {
                    "$sum": {"$cond": [{"$in": ["$userAction", ["rejected", "discarded"]]}, 1, 0]}
                },
                "edited": {"$sum": {"$cond": [{"$eq": ["$userAction", "edited"]}, 1, 0]}},
                "total": {"$sum": 1},
            }
        },
        {"$sort": {"total": -1}},
        {"$limit": 40},
    ]
    try:
        rows = await db.brain_interactions.aggregate(pipeline).to_list(40)
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    for row in rows:
        gid = row.get("_id") or {}
        total = int(row.get("total", 0))
        accepted = int(row.get("accepted", 0))
        rate = round(accepted / total, 3) if total else 0.0
        out.append(
            {
                "feature": gid.get("feature") or "generic",
                "provider": gid.get("provider") or "unknown",
                "model": gid.get("model") or "",
                "accepted": accepted,
                "rejected": int(row.get("rejected", 0)),
                "edited": int(row.get("edited", 0)),
                "total": total,
                "acceptanceRate": rate,
            }
        )
    return out


async def brain_stats(db: AsyncIOMotorDatabase, team_id) -> dict[str, Any]:
    team_oid = parse_object_id(team_id)
    total = await db.brain_interactions.count_documents({"teamId": team_oid})
    brain_hits = await db.brain_interactions.count_documents(
        {"teamId": team_oid, "route": "brain"}
    )
    external = await db.brain_interactions.count_documents(
        {"teamId": team_oid, "externalCall": True}
    )
    knowledge_count = await db.brain_knowledge.count_documents(
        {"teamId": team_oid, "status": {"$ne": "deleted"}}
    )
    feedback_count = await db.brain_interactions.count_documents(
        {"teamId": team_oid, "userAction": {"$ne": "none"}}
    )
    pct = (brain_hits / total * 100) if total else 0.0
    saved = max(0, brain_hits)
    rates = await acceptance_rates(db, team_id)
    avg_accept = (
        sum(r["acceptanceRate"] for r in rates) / len(rates) if rates else 0.0
    )
    return {
        "totalInteractions": total,
        "brainAnswered": brain_hits,
        "brainPct": round(pct, 1),
        "externalCallsSaved": saved,
        "knowledgeEntries": knowledge_count,
        "externalCalls": external,
        "feedbackCount": feedback_count,
        "avgAcceptanceRate": round(avg_accept * 100, 1),
        "estimatedSavingsInr": round(saved * SAVINGS_INR_PER_BRAIN_HIT, 2),
    }
