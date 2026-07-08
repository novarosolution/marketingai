"""Versioned prompts, acceptance tracking, auto-improve, and A/B tests."""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from typing import Any, Literal

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.ai_features import get_feature_spec
from app.services.ai_prompt_defaults import all_feature_keys, default_prompt_for_feature
from app.services.ai_service import async_call_claude, claude_invoke_available
from app.utils.crud import parse_object_id, serialize_doc

logger = logging.getLogger(__name__)

LOW_ACCEPTANCE_THRESHOLD = 0.55
MIN_SAMPLES_FOR_IMPROVE = 8
MIN_AB_SAMPLES = 6
CLIENT_RULES_MARK = "CLIENT-AWARE OUTPUT RULES"

IMPROVE_SYS = (
    "You improve system prompts for marketing AI assistants. "
    "Output ONLY the improved system prompt text — no markdown fences, no preamble."
)


@dataclass
class PromptResolution:
    template: str
    version_id: str | None
    ab_test_id: str | None = None
    ab_variant: str | None = None  # control | challenger


def merge_versioned_system(version_template: str, caller_system: str) -> str:
    """Replace role portion of caller system with versioned template; keep client KB block."""
    if not caller_system.strip():
        return version_template.strip()
    if CLIENT_RULES_MARK in caller_system:
        idx = caller_system.find(CLIENT_RULES_MARK)
        suffix = caller_system[idx:]
        return f"{version_template.strip()}\n\n{suffix}"
    return f"{version_template.strip()}\n\n{caller_system.strip()}"


async def ensure_default_prompts(db: AsyncIOMotorDatabase, team_id) -> None:
    team_oid = parse_object_id(team_id)
    for feature in all_feature_keys():
        live = await db.ai_prompt_versions.find_one(
            {"teamId": team_oid, "feature": feature, "status": "live"}
        )
        if live:
            continue
        template = default_prompt_for_feature(feature)
        spec = get_feature_spec(feature)
        label = f"v1 · {spec.label if spec else feature}"
        await db.ai_prompt_versions.insert_one(
            {
                "teamId": team_oid,
                "feature": feature,
                "version": 1,
                "label": label,
                "template": template,
                "status": "live",
                "parentVersionId": None,
                "improvementNotes": "Baseline template",
                "createdAt": utc_now(),
                "approvedAt": utc_now(),
                "approvedBy": None,
                "approvedByName": "system",
            }
        )


async def _version_stats(db: AsyncIOMotorDatabase, team_id, version_id) -> dict[str, Any]:
    team_oid = parse_object_id(team_id)
    version_oid = parse_object_id(version_id)
    pipeline = [
        {
            "$match": {
                "teamId": team_oid,
                "promptVersionId": version_oid,
                "userAction": {"$in": ["accepted", "edited", "rejected", "discarded"]},
            }
        },
        {
            "$group": {
                "_id": None,
                "total": {"$sum": 1},
                "accepted": {"$sum": {"$cond": [{"$eq": ["$userAction", "accepted"]}, 1, 0]}},
                "edited": {"$sum": {"$cond": [{"$eq": ["$userAction", "edited"]}, 1, 0]}},
                "rejected": {
                    "$sum": {
                        "$cond": [
                            {"$in": ["$userAction", ["rejected", "discarded"]]},
                            1,
                            0,
                        ]
                    }
                },
            }
        },
    ]
    try:
        rows = await db.brain_interactions.aggregate(pipeline).to_list(1)
    except Exception:
        return _empty_stats()
    if not rows:
        return _empty_stats()
    row = rows[0]
    total = int(row.get("total", 0))
    accepted = int(row.get("accepted", 0))
    edited = int(row.get("edited", 0))
    rejected = int(row.get("rejected", 0))
    positive = accepted + edited
    return {
        "total": total,
        "accepted": accepted,
        "edited": edited,
        "rejected": rejected,
        "acceptanceRate": round(positive / total, 3) if total else 0.0,
        "editRate": round(edited / total, 3) if total else 0.0,
    }


def _empty_stats() -> dict[str, Any]:
    return {
        "total": 0,
        "accepted": 0,
        "edited": 0,
        "rejected": 0,
        "acceptanceRate": 0.0,
        "editRate": 0.0,
    }


def _ab_bucket(team_id, feature: str, user_id, test_id: str) -> Literal["control", "challenger"]:
    key = f"{team_id}:{feature}:{user_id or 'anon'}:{test_id}"
    h = int(hashlib.md5(key.encode()).hexdigest(), 16)
    return "control" if h % 2 == 0 else "challenger"


async def resolve_prompt_for_feature(
    db: AsyncIOMotorDatabase,
    team_id,
    feature: str,
    *,
    user_id=None,
) -> PromptResolution:
    await ensure_default_prompts(db, team_id)
    team_oid = parse_object_id(team_id)

    active_test = await db.ai_prompt_ab_tests.find_one(
        {"teamId": team_oid, "feature": feature, "status": "running"}
    )
    if active_test:
        variant = _ab_bucket(team_id, feature, user_id, str(active_test["_id"]))
        version_id = (
            active_test["controlVersionId"]
            if variant == "control"
            else active_test["challengerVersionId"]
        )
        doc = await db.ai_prompt_versions.find_one({"_id": version_id})
        if doc:
            return PromptResolution(
                template=doc.get("template", ""),
                version_id=str(doc["_id"]),
                ab_test_id=str(active_test["_id"]),
                ab_variant=variant,
            )

    live = await db.ai_prompt_versions.find_one(
        {"teamId": team_oid, "feature": feature, "status": "live"}
    )
    if live:
        return PromptResolution(template=live.get("template", ""), version_id=str(live["_id"]))
    return PromptResolution(template=default_prompt_for_feature(feature), version_id=None)


async def apply_versioned_system(
    db: AsyncIOMotorDatabase,
    team_id,
    feature: str,
    caller_system: str,
    *,
    user_id=None,
) -> tuple[str, dict[str, Any]]:
    resolution = await resolve_prompt_for_feature(db, team_id, feature, user_id=user_id)
    merged = merge_versioned_system(resolution.template, caller_system)
    meta = {
        "promptVersionId": resolution.version_id,
        "promptAbTestId": resolution.ab_test_id,
        "promptAbVariant": resolution.ab_variant,
    }
    return merged, meta


def _serialize_version(doc: dict, stats: dict | None = None) -> dict[str, Any]:
    out = serialize_doc(doc)
    out["id"] = out["_id"]
    out["stats"] = stats or _empty_stats()
    if out.get("createdAt"):
        out["createdAt"] = str(out["createdAt"])
    return out


async def list_prompt_dashboard(db: AsyncIOMotorDatabase, team_id) -> dict[str, Any]:
    await ensure_default_prompts(db, team_id)
    team_oid = parse_object_id(team_id)
    features_out: list[dict[str, Any]] = []

    for feature in all_feature_keys():
        spec = get_feature_spec(feature)
        versions = (
            await db.ai_prompt_versions.find({"teamId": team_oid, "feature": feature})
            .sort("version", -1)
            .to_list(20)
        )
        version_reads = []
        live_version = None
        for v in versions:
            stats = await _version_stats(db, team_id, v["_id"])
            row = _serialize_version(v, stats)
            version_reads.append(row)
            if v.get("status") == "live":
                live_version = row

        active_ab = await db.ai_prompt_ab_tests.find_one(
            {"teamId": team_oid, "feature": feature, "status": {"$in": ["running", "ready_to_promote"]}}
        )
        ab_read = None
        if active_ab:
            control_stats = await _version_stats(db, team_id, active_ab["controlVersionId"])
            challenger_stats = await _version_stats(db, team_id, active_ab["challengerVersionId"])
            ab_read = serialize_doc(active_ab)
            ab_read["id"] = ab_read["_id"]
            ab_read["controlStats"] = control_stats
            ab_read["challengerStats"] = challenger_stats

        features_out.append(
            {
                "feature": feature,
                "featureLabel": spec.label if spec else feature,
                "liveVersion": live_version,
                "versions": version_reads,
                "activeAbTest": ab_read,
            }
        )

    return {"features": features_out, "lowAcceptanceThreshold": LOW_ACCEPTANCE_THRESHOLD}


async def _sample_interactions(
    db: AsyncIOMotorDatabase,
    team_id,
    feature: str,
    *,
    actions: list[str],
    limit: int = 5,
) -> list[dict[str, Any]]:
    team_oid = parse_object_id(team_id)
    cursor = db.brain_interactions.find(
        {"teamId": team_oid, "feature": feature, "userAction": {"$in": actions}}
    ).sort("createdAt", -1).limit(limit)
    return await cursor.to_list(limit)


async def propose_improved_prompt(
    db: AsyncIOMotorDatabase,
    team_id,
    feature: str,
    *,
    force: bool = False,
) -> dict[str, Any]:
    await ensure_default_prompts(db, team_id)
    team_oid = parse_object_id(team_id)

    live = await db.ai_prompt_versions.find_one(
        {"teamId": team_oid, "feature": feature, "status": "live"}
    )
    if not live:
        return {"feature": feature, "skipped": True, "reason": "No live version"}

    stats = await _version_stats(db, team_id, live["_id"])
    if not force:
        if stats["total"] < MIN_SAMPLES_FOR_IMPROVE:
            return {
                "feature": feature,
                "skipped": True,
                "reason": f"Need {MIN_SAMPLES_FOR_IMPROVE}+ feedback samples (have {stats['total']})",
            }
        if stats["acceptanceRate"] >= LOW_ACCEPTANCE_THRESHOLD:
            return {
                "feature": feature,
                "skipped": True,
                "reason": f"Acceptance {stats['acceptanceRate']:.0%} is above threshold",
            }

    pending = await db.ai_prompt_versions.find_one(
        {"teamId": team_oid, "feature": feature, "status": "pending_review"}
    )
    if pending:
        return {
            "feature": feature,
            "proposedVersionId": str(pending["_id"]),
            "skipped": True,
            "reason": "Improvement already pending review",
        }

    accepted = await _sample_interactions(
        db, team_id, feature, actions=["accepted"], limit=4
    )
    edited = await _sample_interactions(db, team_id, feature, actions=["edited"], limit=4)
    rejected = await _sample_interactions(
        db, team_id, feature, actions=["rejected", "discarded"], limit=4
    )

    examples = []
    for row in accepted:
        examples.append(
            f"ACCEPTED prompt: {row.get('prompt','')[:300]}\n"
            f"Response: {row.get('response','')[:400]}"
        )
    for row in edited:
        examples.append(
            f"EDITED prompt: {row.get('prompt','')[:300]}\n"
            f"Original: {row.get('originalResponse', row.get('response',''))[:300]}\n"
            f"User preferred: {row.get('editedResponse','')[:400]}"
        )
    for row in rejected:
        examples.append(
            f"REJECTED prompt: {row.get('prompt','')[:300]}\n"
            f"Response: {row.get('response','')[:300]}\n"
            f"Reason: {row.get('rejectReason','')[:120]}"
        )

    improve_prompt = (
        f"Feature: {feature}\n"
        f"Current acceptance rate: {stats['acceptanceRate']:.0%} "
        f"({stats['total']} samples, edit rate {stats['editRate']:.0%})\n\n"
        f"CURRENT SYSTEM PROMPT:\n{live.get('template','')}\n\n"
        f"USER FEEDBACK EXAMPLES:\n" + "\n---\n".join(examples[:10])
        + "\n\nWrite an improved system prompt that increases acceptance while keeping "
        "India SMB context, brand safety, and 'propose only — never claim sends/spend' rules."
    )

    improved: str
    if claude_invoke_available():
        try:
            improved = await async_call_claude(
                [{"role": "user", "content": improve_prompt}],
                system=IMPROVE_SYS,
                max_tokens=1200,
            )
        except Exception:
            logger.warning("Claude prompt improve unavailable — using heuristic fallback", exc_info=True)
            improved = (
                live.get("template", "")
                + "\n\nIMPROVED RULES: Lead with the client's brand name when known. "
                "Use shorter paragraphs. Always end with one clear next step. "
                "Never invent prices or offers not in the knowledge base."
            )
    else:
        improved = (
            live.get("template", "")
            + "\n\nIMPROVED RULES: Lead with the client's brand name when known. "
            "Use shorter paragraphs. Always end with one clear next step. "
            "Never invent prices or offers not in the knowledge base."
        )

    latest = await db.ai_prompt_versions.find_one(
        {"teamId": team_oid, "feature": feature}, sort=[("version", -1)]
    )
    next_version = int((latest or {}).get("version", 1)) + 1
    doc = {
        "teamId": team_oid,
        "feature": feature,
        "version": next_version,
        "label": f"v{next_version} · auto-improved",
        "template": improved.strip(),
        "status": "pending_review",
        "parentVersionId": live["_id"],
        "improvementNotes": (
            f"Auto-proposed from {stats['acceptanceRate']:.0%} acceptance "
            f"({stats['total']} samples)"
        ),
        "createdAt": utc_now(),
        "approvedAt": None,
        "approvedBy": None,
        "approvedByName": "",
    }
    result = await db.ai_prompt_versions.insert_one(doc)
    return {
        "feature": feature,
        "proposedVersionId": str(result.inserted_id),
        "skipped": False,
        "reason": "",
    }


async def run_auto_improve_job(db: AsyncIOMotorDatabase) -> list[dict[str, Any]]:
    """Scan all teams/features with low acceptance and propose improvements."""
    results: list[dict[str, Any]] = []
    teams = await db.teams.find({}).to_list(200)
    for team in teams:
        await ensure_default_prompts(db, team["_id"])
        for feature in all_feature_keys():
            live = await db.ai_prompt_versions.find_one(
                {"teamId": team["_id"], "feature": feature, "status": "live"}
            )
            if not live:
                continue
            stats = await _version_stats(db, team["_id"], live["_id"])
            if stats["total"] < MIN_SAMPLES_FOR_IMPROVE:
                continue
            if stats["acceptanceRate"] >= LOW_ACCEPTANCE_THRESHOLD:
                continue
            result = await propose_improved_prompt(db, team["_id"], feature)
            if not result.get("skipped"):
                results.append(result)
    return results


async def approve_prompt_version(
    db: AsyncIOMotorDatabase,
    team_id,
    version_id: str,
    user: dict,
    *,
    start_ab_test: bool = True,
    notes: str = "",
) -> dict[str, Any]:
    team_oid = parse_object_id(team_id)
    version = await db.ai_prompt_versions.find_one(
        {"_id": parse_object_id(version_id), "teamId": team_oid}
    )
    if not version:
        raise HTTPException(status_code=404, detail="Prompt version not found")
    if version.get("status") != "pending_review":
        raise HTTPException(status_code=400, detail="Version is not pending review")

    feature = version["feature"]
    live = await db.ai_prompt_versions.find_one(
        {"teamId": team_oid, "feature": feature, "status": "live"}
    )
    if not live:
        raise HTTPException(status_code=400, detail="No live version to compare against")

    now = utc_now()
    await db.ai_prompt_versions.update_one(
        {"_id": version["_id"]},
        {
            "$set": {
                "status": "ab_challenger" if start_ab_test else "live",
                "approvedAt": now,
                "approvedBy": user["_id"],
                "approvedByName": user.get("name", user.get("email", "")),
                "improvementNotes": notes or version.get("improvementNotes", ""),
            }
        },
    )

    ab_id = None
    if start_ab_test:
        existing = await db.ai_prompt_ab_tests.find_one(
            {"teamId": team_oid, "feature": feature, "status": "running"}
        )
        if existing:
            raise HTTPException(status_code=400, detail="A/B test already running for this feature")
        ab_doc = {
            "teamId": team_oid,
            "feature": feature,
            "status": "running",
            "controlVersionId": live["_id"],
            "challengerVersionId": version["_id"],
            "winner": None,
            "startedAt": now,
            "endedAt": None,
            "minSamplesPerVariant": MIN_AB_SAMPLES,
        }
        ins = await db.ai_prompt_ab_tests.insert_one(ab_doc)
        ab_id = str(ins.inserted_id)
    else:
        await db.ai_prompt_versions.update_one(
            {"_id": live["_id"]}, {"$set": {"status": "retired"}}
        )
        await db.ai_prompt_versions.update_one(
            {"_id": version["_id"]}, {"$set": {"status": "live"}}
        )

    return {"versionId": version_id, "abTestId": ab_id, "startedAbTest": start_ab_test}


async def evaluate_ab_tests(db: AsyncIOMotorDatabase, team_id) -> list[dict[str, Any]]:
    team_oid = parse_object_id(team_id)
    tests = await db.ai_prompt_ab_tests.find(
        {"teamId": team_oid, "status": "running"}
    ).to_list(50)
    updated: list[dict[str, Any]] = []
    for test in tests:
        control_stats = await _version_stats(db, team_id, test["controlVersionId"])
        challenger_stats = await _version_stats(db, team_id, test["challengerVersionId"])
        min_n = int(test.get("minSamplesPerVariant", MIN_AB_SAMPLES))
        if control_stats["total"] < min_n or challenger_stats["total"] < min_n:
            continue
        winner = None
        if challenger_stats["acceptanceRate"] > control_stats["acceptanceRate"]:
            winner = "challenger"
        elif control_stats["acceptanceRate"] > challenger_stats["acceptanceRate"]:
            winner = "control"
        if winner:
            await db.ai_prompt_ab_tests.update_one(
                {"_id": test["_id"]},
                {"$set": {"status": "ready_to_promote", "winner": winner}},
            )
            updated.append({"testId": str(test["_id"]), "winner": winner, "feature": test["feature"]})
    return updated


async def promote_ab_winner(
    db: AsyncIOMotorDatabase,
    team_id,
    test_id: str,
    user: dict,
    winner: Literal["control", "challenger"],
) -> dict[str, Any]:
    team_oid = parse_object_id(team_id)
    test = await db.ai_prompt_ab_tests.find_one(
        {"_id": parse_object_id(test_id), "teamId": team_oid}
    )
    if not test:
        raise HTTPException(status_code=404, detail="A/B test not found")
    if test.get("status") not in ("running", "ready_to_promote"):
        raise HTTPException(status_code=400, detail="Test is not promotable")

    winner_id = test["challengerVersionId"] if winner == "challenger" else test["controlVersionId"]
    loser_id = test["controlVersionId"] if winner == "challenger" else test["challengerVersionId"]
    feature = test["feature"]
    now = utc_now()

    await db.ai_prompt_versions.update_many(
        {"teamId": team_oid, "feature": feature, "status": "live"},
        {"$set": {"status": "retired"}},
    )
    await db.ai_prompt_versions.update_one(
        {"_id": winner_id},
        {
            "$set": {
                "status": "live",
                "approvedAt": now,
                "approvedBy": user["_id"],
                "approvedByName": user.get("name", user.get("email", "")),
            }
        },
    )
    await db.ai_prompt_versions.update_one(
        {"_id": loser_id}, {"$set": {"status": "retired"}}
    )
    await db.ai_prompt_ab_tests.update_one(
        {"_id": test["_id"]},
        {"$set": {"status": "completed", "winner": winner, "endedAt": now}},
    )
    return {"testId": test_id, "winner": winner, "liveVersionId": str(winner_id)}


async def reject_prompt_version(
    db: AsyncIOMotorDatabase,
    team_id,
    version_id: str,
) -> None:
    team_oid = parse_object_id(team_id)
    version = await db.ai_prompt_versions.find_one(
        {"_id": parse_object_id(version_id), "teamId": team_oid}
    )
    if not version:
        raise HTTPException(status_code=404, detail="Prompt version not found")
    if version.get("status") != "pending_review":
        raise HTTPException(status_code=400, detail="Only pending versions can be rejected")
    await db.ai_prompt_versions.update_one(
        {"_id": version["_id"]}, {"$set": {"status": "retired"}}
    )
