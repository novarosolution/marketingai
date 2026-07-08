"""Team AI settings persistence and budget checks."""

from __future__ import annotations

from datetime import UTC, datetime

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.ai_settings import AISettings, AISettingsUpdate, DEFAULT_FEATURE_MODES, CascadeMode
from app.models.common import utc_now
from app.utils.crud import parse_object_id


async def get_team_ai_settings(db: AsyncIOMotorDatabase, team_id) -> AISettings:
    team = await db.teams.find_one({"_id": parse_object_id(team_id)})
    raw = (team or {}).get("aiSettings") or {}
    merged_modes = {**DEFAULT_FEATURE_MODES, **(raw.get("featureModes") or {})}
    raw["featureModes"] = merged_modes
    if "featureProviderOverrides" not in raw:
        raw["featureProviderOverrides"] = {}
    if "guardrailsEnabled" not in raw:
        raw["guardrailsEnabled"] = True
    if "guardrailFeatures" not in raw:
        raw["guardrailFeatures"] = {}
    if "aiTone" not in raw:
        raw["aiTone"] = "balanced"
    return AISettings.model_validate(raw)


async def update_team_ai_settings(
    db: AsyncIOMotorDatabase,
    team_id,
    payload: AISettingsUpdate,
) -> AISettings:
    current = await get_team_ai_settings(db, team_id)
    data = current.model_dump(by_alias=True)
    incoming = payload.model_dump(by_alias=True, exclude_unset=True)
    if "featureModes" in incoming and incoming["featureModes"]:
        data["featureModes"] = {**data.get("featureModes", {}), **incoming["featureModes"]}
        incoming.pop("featureModes")
    if "featureProviderOverrides" in incoming and incoming["featureProviderOverrides"]:
        data["featureProviderOverrides"] = {
            **data.get("featureProviderOverrides", {}),
            **incoming["featureProviderOverrides"],
        }
        incoming.pop("featureProviderOverrides")
    if "guardrailFeatures" in incoming and incoming["guardrailFeatures"]:
        data["guardrailFeatures"] = {
            **data.get("guardrailFeatures", {}),
            **incoming["guardrailFeatures"],
        }
        incoming.pop("guardrailFeatures")
    data.update(incoming)
    await db.teams.update_one(
        {"_id": parse_object_id(team_id)},
        {"$set": {"aiSettings": data, "updatedAt": utc_now()}},
        upsert=False,
    )
    return AISettings.model_validate(data)


def resolve_feature_mode(settings: AISettings, feature: str, *, near_budget: bool) -> CascadeMode:
    from app.config import settings as app_settings
    from app.services.ai_features import get_feature_spec

    spec = get_feature_spec(feature)
    default: CascadeMode = spec.default_mode if spec else "draft+finalize"  # type: ignore[assignment]
    mode = settings.feature_modes.get(feature) or default
    if app_settings.bedrock_prefer_over_claude and app_settings.bedrock_configured():
        if mode == "claude-only":
            return "free-only"
    if mode == "claude-only":
        return mode
    if near_budget:
        return "free-only"
    return mode


async def claude_tokens_this_month(db: AsyncIOMotorDatabase, team_id) -> int:
    now = datetime.now(UTC)
    month_start = datetime(now.year, now.month, 1, tzinfo=UTC)
    pipeline = [
        {
            "$match": {
                "teamId": parse_object_id(team_id),
                "provider": "claude",
                "at": {"$gte": month_start},
            }
        },
        {
            "$group": {
                "_id": None,
                "tokens": {"$sum": {"$add": ["$inputTokens", "$outputTokens"]}},
            }
        },
    ]
    rows = await db.ai_model_calls.aggregate(pipeline).to_list(1)
    return int(rows[0]["tokens"]) if rows else 0


async def is_near_claude_budget(db: AsyncIOMotorDatabase, team_id) -> tuple[bool, float]:
    settings = await get_team_ai_settings(db, team_id)
    used = await claude_tokens_this_month(db, team_id)
    budget = settings.monthly_claude_token_budget or 500_000
    pct = (used / budget * 100) if budget else 0
    near = pct >= settings.budget_prefers_free_threshold_pct
    return near, pct


async def log_model_call(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    client_id: str | None,
    feature: str,
    mode: str,
    provider: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cached: bool = False,
    stage: str = "final",
    user_id=None,
) -> None:
    doc = {
        "teamId": parse_object_id(team_id),
        "clientId": parse_object_id(client_id) if client_id else None,
        "userId": user_id,
        "feature": feature,
        "mode": mode,
        "provider": provider,
        "model": model,
        "inputTokens": input_tokens,
        "outputTokens": output_tokens,
        "cached": cached,
        "stage": stage,
        "at": utc_now(),
    }
    await db.ai_model_calls.insert_one(doc)


async def usage_summary(db: AsyncIOMotorDatabase, team_id) -> dict:
    settings = await get_team_ai_settings(db, team_id)
    used = await claude_tokens_this_month(db, team_id)
    budget = settings.monthly_claude_token_budget
    pct = (used / budget * 100) if budget else 0

    now = datetime.now(UTC)
    month_start = datetime(now.year, now.month, 1, tzinfo=UTC)
    match = {"teamId": parse_object_id(team_id), "at": {"$gte": month_start}}

    by_provider = await db.ai_model_calls.aggregate(
        [
            {"$match": match},
            {
                "$group": {
                    "_id": "$provider",
                    "calls": {"$sum": 1},
                    "tokens": {"$sum": {"$add": ["$inputTokens", "$outputTokens"]}},
                }
            },
        ]
    ).to_list(20)

    by_feature = await db.ai_model_calls.aggregate(
        [
            {"$match": match},
            {
                "$group": {
                    "_id": "$feature",
                    "calls": {"$sum": 1},
                    "tokens": {"$sum": {"$add": ["$inputTokens", "$outputTokens"]}},
                }
            },
            {"$sort": {"calls": -1}},
            {"$limit": 15},
        ]
    ).to_list(15)

    free_tokens = sum(r["tokens"] for r in by_provider if r["_id"] != "claude")
    # Rough savings: Claude ~₹0.002/token vs free
    savings = free_tokens * 0.002

    return {
        "month": now.strftime("%Y-%m"),
        "totalCalls": sum(r["calls"] for r in by_provider),
        "claudeTokens": used,
        "freeTokens": free_tokens,
        "estimatedSavingsInr": round(savings, 2),
        "byProvider": [
            {"provider": r["_id"], "calls": r["calls"], "tokens": r["tokens"]} for r in by_provider
        ],
        "byFeature": [
            {"feature": r["_id"], "calls": r["calls"], "tokens": r["tokens"]} for r in by_feature
        ],
        "budgetUsedPct": round(pct, 1),
        "monthlyClaudeTokenBudget": budget,
    }


async def feature_mode_map(db: AsyncIOMotorDatabase, team_id) -> list[dict]:
    """Full feature routing map for Settings UI."""
    from app.services.ai_features import FEATURE_REGISTRY, mode_label
    from app.services.ai_task_routing import get_task_routing

    settings = await get_team_ai_settings(db, team_id)
    rows: list[dict] = []
    for spec in FEATURE_REGISTRY:
        assigned = settings.feature_modes.get(spec.key, spec.default_mode)
        routing = get_task_routing(spec.key)
        rows.append(
            {
                "key": spec.key,
                "label": spec.label,
                "category": spec.category,
                "defaultMode": spec.default_mode,
                "assignedMode": assigned,
                "modeLabel": mode_label(assigned),
                "endpoint": spec.endpoint,
                "description": spec.description,
                "recommendedLabel": routing.recommended_label,
                "recommendedReason": routing.recommended_reason,
                "assignedProvider": settings.feature_provider_overrides.get(spec.key, "auto"),
            }
        )
    return rows
