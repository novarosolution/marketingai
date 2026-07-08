"""Client-aware AI system prompts and context metadata for the UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.ai import ContextUsedSummary
from app.models.ai_guardrails import GuardrailReport
from app.services.ai_persona import CLIENT_AWARE_RULES, build_feature_system
from app.services.context import get_client_context, get_client_doc
from app.utils.crud import parse_object_id

# Re-export for backward compatibility
__all__ = ["CLIENT_AWARE_RULES", "ClientAIPackage", "build_client_system", "prepare_client_ai"]

ROLE_STRATEGIST = "Marketing strategy and channel planning."
ROLE_CRM = "CRM pipeline, deals, and contact insights."
ROLE_COPY = "On-brand marketing copy for client deliverables."
ROLE_EMAIL = "Email campaigns and conversion copy."
ROLE_SOCIAL = "Social content planning for Indian SMB clients."
ROLE_SOCIAL_COMMUNITY = "Community replies and engagement."
ROLE_STUDIO = "Studio content generation (captions, ads, blogs)."
ROLE_STUDIO_ADS = "Performance ad copy."
ROLE_STUDIO_BLOG = "Blog and long-form content."
ROLE_STUDIO_REPURPOSE = "Repurposing long-form into channel snippets."
ROLE_SEO = "Local SEO for Gujarat SMB clients."
ROLE_GBP = "Google Business Profile posts."
ROLE_ADS = "Paid media optimization."
ROLE_BRIEFING = "Daily agency briefing."


@dataclass
class ClientAIPackage:
    client_id: str | None
    knowledge_base: str
    context_used: ContextUsedSummary
    system_block: str = ""

    @classmethod
    def empty(cls) -> ClientAIPackage:
        return cls(
            client_id=None,
            knowledge_base="",
            context_used=ContextUsedSummary(),
            system_block=CLIENT_AWARE_RULES.strip(),
        )


def extract_context_used(client: dict[str, Any], *, assets: list[dict] | None = None) -> ContextUsedSummary:
    profile = client.get("brandProfile") or {}
    voice = profile.get("voice") or {}
    goals = profile.get("goals") or {}

    offerings = [
        o.get("name", "")
        for o in (profile.get("offerings") or [])
        if o.get("name")
    ]
    personas = [
        p.get("name") or p.get("description", "")[:80]
        for p in (profile.get("personas") or [])
        if p.get("name") or p.get("description")
    ]
    asset_descriptions = []
    for a in (assets or [])[:5]:
        desc = a.get("visionDescription") or ""
        if desc:
            asset_descriptions.append(f"{a.get('name', 'asset')}: {desc[:160]}")

    return ContextUsedSummary(
        clientId=str(client.get("_id", "")),
        brandName=profile.get("brandName") or client.get("name", ""),
        oneLiner=profile.get("oneLiner") or client.get("brandNotes", ""),
        tone=voice.get("tone", ""),
        doSay=list(voice.get("doSay") or []),
        dontSay=list(voice.get("dontSay") or []),
        offerings=offerings[:8],
        usps=list(profile.get("usps") or [])[:6],
        personas=personas[:4],
        goals=list(goals.get("goals") or [])[:5],
        priorityChannels=list(goals.get("priorityChannels") or [])[:5],
        assetDescriptions=asset_descriptions,
    )


def build_client_system(
    role: str,
    pkg: ClientAIPackage,
    *,
    tone: str = "balanced",
    feature: str = "generic",
) -> str:
    return build_feature_system(feature, role, tone=tone, pkg=pkg if pkg.client_id else None)


async def prepare_client_ai(
    db: AsyncIOMotorDatabase,
    client_id: str | None,
    *,
    include_metrics: bool = True,
    include_activity: bool = True,
) -> ClientAIPackage:
    if not client_id:
        return ClientAIPackage.empty()

    client = await get_client_doc(db, client_id)
    kb = await get_client_context(
        db,
        client_id,
        include_metrics=include_metrics,
        include_activity=include_activity,
    )
    assets = (
        await db.assets.find({"clientId": parse_object_id(client_id), "visionDescription": {"$ne": ""}})
        .sort("visionAnalyzedAt", -1)
        .limit(5)
        .to_list(5)
    )
    context_used = extract_context_used(client, assets=assets)
    system_block = build_client_system("", ClientAIPackage(client_id, kb, context_used))
    return ClientAIPackage(
        client_id=client_id,
        knowledge_base=kb,
        context_used=context_used,
        system_block=system_block,
    )


async def client_aware_json(
    db: AsyncIOMotorDatabase,
    client_id: str | None,
    role: str,
    user_prompt: str,
    *,
    max_tokens: int = 1500,
    feature: str = "generic",
    user: dict | None = None,
) -> tuple[Any, ContextUsedSummary | None, GuardrailReport | None]:
    from app.services.ai_generator import generate_json
    from app.services.ai_guardrails.checks import content_type_for_feature
    from app.services.ai_guardrails.runner import run_guardrails_on_output
    from app.services.ai_settings_service import get_team_ai_settings
    import json

    pkg = await prepare_client_ai(db, client_id)
    tone = "balanced"
    if user and user.get("teamId"):
        tone = (await get_team_ai_settings(db, user["teamId"])).ai_tone
    system = build_client_system(role, pkg, tone=tone, feature=feature)
    if user and db and user.get("teamId") and user.get("_id"):
        from app.services.memory.context import enrich_system_with_memory

        system, _ = await enrich_system_with_memory(
            db,
            system,
            team_id=user["teamId"],
            user_id=user["_id"],
            query=user_prompt[:500],
            client_id=client_id,
        )
    team_id = user.get("teamId") if user else None
    user_id = user.get("_id") if user else None
    data = await generate_json(
        user_prompt,
        system=system,
        max_tokens=max_tokens,
        feature=feature,
        db=db,
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )
    guardrails = None
    if db and team_id:
        text_blob = json.dumps(data, default=str) if data is not None else ""
        guardrails = await run_guardrails_on_output(
            db,
            team_id=team_id,
            feature=feature,
            output_text=text_blob,
            client_id=client_id,
            context_used=pkg.context_used if pkg.client_id else None,
            content_type=content_type_for_feature(feature),
        )
    return data, pkg.context_used if pkg.client_id else None, guardrails


async def client_aware_text(
    db: AsyncIOMotorDatabase,
    client_id: str | None,
    role: str,
    user_prompt: str,
    *,
    max_tokens: int = 1200,
    feature: str = "generic",
    user: dict | None = None,
) -> tuple[str, ContextUsedSummary | None, GuardrailReport | None]:
    from app.services.ai_generator import generate_text
    from app.services.ai_guardrails.runner import run_guardrails_on_output
    from app.services.ai_guardrails.checks import content_type_for_feature

    from app.services.ai_settings_service import get_team_ai_settings

    pkg = await prepare_client_ai(db, client_id)
    tone = "balanced"
    if user and user.get("teamId"):
        tone = (await get_team_ai_settings(db, user["teamId"])).ai_tone
    system = build_client_system(role, pkg, tone=tone, feature=feature)
    if user and db and user.get("teamId") and user.get("_id"):
        from app.services.memory.context import enrich_system_with_memory

        system, _ = await enrich_system_with_memory(
            db,
            system,
            team_id=user["teamId"],
            user_id=user["_id"],
            query=user_prompt[:500],
            client_id=client_id,
        )
    team_id = user.get("teamId") if user else None
    user_id = user.get("_id") if user else None
    text = await generate_text(
        user_prompt,
        system=system,
        max_tokens=max_tokens,
        feature=feature,
        db=db,
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )
    guardrails = None
    if db and team_id:
        guardrails = await run_guardrails_on_output(
            db,
            team_id=team_id,
            feature=feature,
            output_text=text,
            client_id=client_id,
            context_used=pkg.context_used if pkg.client_id else None,
            content_type=content_type_for_feature(feature),
        )
    return text, pkg.context_used if pkg.client_id else None, guardrails
