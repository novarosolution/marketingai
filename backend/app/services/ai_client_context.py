"""Client-aware AI system prompts and context metadata for the UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.ai import ContextUsedSummary
from app.services.context import get_client_context, get_client_doc
from app.utils.crud import parse_object_id

CLIENT_AWARE_RULES = """
CLIENT-AWARE OUTPUT RULES (mandatory when a client knowledge base is attached):
1. Match the client's brand tone exactly. Obey do-say and don't-say word lists strictly.
2. Reference the client's real services/offerings, target personas, and USPs by name — never generic marketing filler.
3. Use ₹, WhatsApp, Instagram Reels, Google Business Profile, and India-local context when relevant.
4. You PROPOSE drafts and recommendations only. Never claim you sent messages, published posts, or spent ad budget. All sends and spend require human approval via ai_proposals.
"""

ROLE_STRATEGIST = (
    "You are Novaro Strategist, the in-house AI marketing strategist for Novaro Solution, "
    "an IT & digital marketing agency in Gujarat, India."
)
ROLE_CRM = "You are Novaro CRM assistant for a Gujarat digital marketing agency."
ROLE_COPY = "You are Novaro copywriter for a Gujarat digital marketing agency."
ROLE_EMAIL = "You are Novaro email strategist."
ROLE_SOCIAL = "You are Novaro social media strategist for Indian SMB clients."
ROLE_SOCIAL_COMMUNITY = "You are Novaro social community manager."
ROLE_STUDIO = "You are Novaro content studio copywriter."
ROLE_STUDIO_ADS = "You are Novaro performance ads copywriter."
ROLE_STUDIO_BLOG = "You are Novaro content strategist."
ROLE_STUDIO_REPURPOSE = "You are Novaro repurposing editor."
ROLE_SEO = "You are Novaro SEO strategist for Gujarat SMB clients."
ROLE_GBP = "You are Novaro local SEO copywriter."
ROLE_ADS = "You are Novaro paid media optimizer for Indian SMB clients."
ROLE_BRIEFING = "You are Novaro daily marketing briefing generator for agency teams."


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


def build_client_system(role: str, pkg: ClientAIPackage) -> str:
    parts = [role.strip(), CLIENT_AWARE_RULES.strip()]
    if pkg.knowledge_base.strip():
        parts.append(f"--- CLIENT KNOWLEDGE BASE ---\n{pkg.knowledge_base.strip()}")
    return "\n\n".join(parts)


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
) -> tuple[Any, ContextUsedSummary | None]:
    from app.services.ai_generator import generate_json

    pkg = await prepare_client_ai(db, client_id)
    system = build_client_system(role, pkg)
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
    return data, pkg.context_used if pkg.client_id else None


async def client_aware_text(
    db: AsyncIOMotorDatabase,
    client_id: str | None,
    role: str,
    user_prompt: str,
    *,
    max_tokens: int = 1200,
    feature: str = "generic",
    user: dict | None = None,
) -> tuple[str, ContextUsedSummary | None]:
    from app.services.ai_generator import generate_text

    pkg = await prepare_client_ai(db, client_id)
    system = build_client_system(role, pkg)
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
    return text, pkg.context_used if pkg.client_id else None
