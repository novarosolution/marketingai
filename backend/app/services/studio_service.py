"""Novaro Studio — premium AI creation hub (text, images, history, templates)."""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.ai_cascade import cascade_generate_json, cascade_generate_text
from app.services.ai_client_context import ROLE_STUDIO, build_client_system, prepare_client_ai
from app.services.ai_proposals import create_proposal
from app.services.ai_task_routing import get_task_routing
from app.services.ai_translate import LANG_NAMES, translate_content
from app.utils.crud import parse_object_id

# Platform character limits for social captions
PLATFORM_LIMITS = {
    "ig": 2200,
    "fb": 63206,
    "linkedin": 3000,
    "x": 280,
}

STYLE_SUFFIXES = {
    "photo": "photorealistic, professional photography, natural lighting",
    "illustration": "flat illustration, vector art, clean lines",
    "3d": "3D render, octane render, soft shadows",
    "minimal": "minimalist, clean composition, lots of whitespace",
    "watercolor": "watercolor painting, soft edges, artistic",
    "cinematic": "cinematic lighting, dramatic mood, film grain",
}

ASPECT_PRESETS: dict[str, tuple[int, int]] = {
    "1:1": (1024, 1024),
    "4:5": (896, 1120),
    "9:16": (768, 1344),
    "16:9": (1344, 768),
    "ig_post": (1080, 1080),
    "ig_portrait": (1080, 1350),
    "ig_story": (1080, 1920),
    "fb_post": (1200, 630),
    "linkedin": (1200, 627),
    "youtube_thumb": (1280, 720),
}

CONTENT_KINDS = {
    "blog": {
        "role": "You are Novaro content strategist writing long-form articles.",
        "prompt": (
            'Write a complete blog article in markdown with H2/H3 sections.\n'
            'Topic: {topic}\nBrief: {context}\nTone: {tone}\n'
            'Return JSON: {{"output":"# Title\\n\\nFull article...","variants":["meta description","pull quote"]}}'
        ),
    },
    "social_caption": {
        "role": ROLE_STUDIO,
        "prompt": (
            "Platform: {platform} (max {char_limit} chars)\nTopic: {topic}\nContext: {context}\nTone: {tone}\n"
            "Include relevant hashtags for Indian SMB audience.\n"
            'Return JSON: {{"output":"best caption with hashtags","variants":["variant 2","variant 3"]}}'
        ),
    },
    "ad_copy": {
        "role": "You are Novaro performance ads copywriter.",
        "prompt": (
            "Write ad copy for {platform} (Meta or Google).\nProduct/offer: {topic}\nContext: {context}\nTone: {tone}\n"
            'Return JSON: {{"output":"primary ad text","variants":["Meta headline","Meta description","Google headline","Google description"]}}'
        ),
    },
    "email": {
        "role": "You are Novaro email strategist.",
        "prompt": (
            "Write a marketing email.\nTopic: {topic}\nContext: {context}\nTone: {tone}\n"
            'Return JSON: {{"output":"Subject: ...\\n\\nBody...","variants":["subject line alt 1","subject line alt 2"]}}'
        ),
    },
    "seo": {
        "role": "You are Novaro SEO strategist for Gujarat SMB clients.",
        "prompt": (
            "Write SEO-optimized content.\nTarget keyword/topic: {topic}\nContext: {context}\nTone: {tone}\n"
            'Return JSON: {{"output":"optimized body copy","variants":["meta title","meta description"]}}'
        ),
    },
    "landing_page": {
        "role": "You are Novaro conversion copywriter.",
        "prompt": (
            "Write landing page copy with hero, benefits, social proof, CTA sections.\n"
            "Offer: {topic}\nContext: {context}\nTone: {tone}\n"
            'Return JSON: {{"output":"full landing page copy","variants":["hero headline alt","CTA alt"]}}'
        ),
    },
    "product_description": {
        "role": ROLE_STUDIO,
        "prompt": (
            "Write a compelling product/service description.\nProduct: {topic}\nDetails: {context}\nTone: {tone}\n"
            'Return JSON: {{"output":"main description","variants":["short blurb","bullet features"]}}'
        ),
    },
    "video_script": {
        "role": "You are Novaro video/reel scriptwriter for Indian social media.",
        "prompt": (
            "Write a short video/reel script with hook, body, CTA. Include scene directions.\n"
            "Topic: {topic}\nContext: {context}\nTone: {tone}\nPlatform: {platform}\n"
            'Return JSON: {{"output":"full script","variants":["15s version","60s version"]}}'
        ),
    },
    "bio": {
        "role": ROLE_STUDIO,
        "prompt": (
            "Write brand bio/about text for {platform}.\nBrand: {topic}\nContext: {context}\nTone: {tone}\n"
            'Return JSON: {{"output":"main bio","variants":["short bio","tagline"]}}'
        ),
    },
    "hashtags_keywords": {
        "role": "You are Novaro social SEO specialist.",
        "prompt": (
            "Generate hashtag sets and SEO keywords.\nTopic/niche: {topic}\nContext: {context}\n"
            'Return JSON: {{"output":"recommended hashtags as text","variants":["keyword list","long-tail keywords"]}}'
        ),
    },
    "caption": {
        "role": ROLE_STUDIO,
        "prompt": (
            "Platform: {platform} (max {char_limit} chars)\nTopic: {topic}\nContext: {context}\nTone: {tone}\n"
            'Return JSON: {{"output":"best caption with hashtags","variants":["variant 2","variant 3"]}}'
        ),
    },
    "blog_draft": {
        "role": "You are Novaro content strategist writing long-form articles.",
        "prompt": (
            'Write a complete blog article in markdown.\nTopic: {topic}\nBrief: {context}\nTone: {tone}\n'
            'Return JSON: {{"output":"# Title\\n\\nFull article...","variants":["meta description"]}}'
        ),
    },
    "repurpose": {
        "role": "You are Novaro repurposing editor.",
        "prompt": (
            "Repurpose long-form content into platform-specific short posts.\n"
            "Long-form:\n{long_form}\nPlatform: {platform}\nTone: {tone}\n"
            'Return JSON: {{"output":"main version","variants":["IG","LinkedIn","WhatsApp"]}}'
        ),
    },
}

STARTER_TEMPLATES = [
    {"kind": "social_caption", "name": "Instagram product launch", "topic": "New service launch", "context": "Highlight benefits, CTA to DM", "platform": "ig"},
    {"kind": "blog", "name": "Educational blog post", "topic": "How-to guide for your audience", "context": "SEO-friendly, 800 words", "platform": "blog"},
    {"kind": "ad_copy", "name": "Meta lead gen ad", "topic": "Free consultation offer", "context": "Urgency + social proof", "platform": "meta"},
    {"kind": "email", "name": "Newsletter welcome", "topic": "Welcome new subscribers", "context": "Warm intro + first CTA", "platform": "email"},
    {"kind": "video_script", "name": "15s Reel hook", "topic": "Quick tip for audience", "context": "Hook in first 3 seconds", "platform": "ig"},
    {"kind": "seo", "name": "Local SEO page", "topic": "Service + city name", "context": "Include meta description", "platform": "web"},
]


def _resolve_kind(kind: str) -> str:
    aliases = {"ad_copy_legacy": "ad_copy", "caption": "social_caption"}
    return aliases.get(kind, kind)


async def generate_studio_content(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    kind: str,
    topic: str,
    context: str = "",
    platform: str = "ig",
    tone: str = "",
    long_form: str = "",
    team_id,
    user_id=None,
    forced_provider: str | None = None,
) -> dict[str, Any]:
    """Generate brand-aware studio content and save to history."""
    resolved = _resolve_kind(kind)
    spec = CONTENT_KINDS.get(resolved)
    if not spec:
        raise ValueError(f"Unknown studio kind: {kind}")

    pkg = await prepare_client_ai(db, client_id)
    from app.services.ai_settings_service import get_team_ai_settings

    novaro_tone = (await get_team_ai_settings(db, team_id)).ai_tone if team_id else "balanced"
    system = build_client_system(spec["role"], pkg, tone=novaro_tone, feature="studio")
    char_limit = PLATFORM_LIMITS.get(platform.lower(), 2200)
    tone_val = tone or (pkg.context_used.tone if pkg.context_used else "") or "professional, warm"

    user_prompt = spec["prompt"].format(
        topic=topic or "General brand content",
        context=context,
        platform=platform,
        tone=tone_val,
        char_limit=char_limit,
        long_form=long_form or context,
    )

    data, trace = await cascade_generate_json(
        db,
        user_prompt,
        system=system,
        max_tokens=2500,
        feature="studio",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
        forced_provider=forced_provider,
    )

    if isinstance(data, list):
        data = {"output": "\n".join(str(x) for x in data), "variants": []}
    elif not isinstance(data, dict):
        data = {"output": str(data), "variants": []}

    routing = get_task_routing(resolved)
    result = {
        "kind": resolved,
        "output": data.get("output", ""),
        "variants": [str(v) for v in data.get("variants", [])[:5]],
        "contextUsed": pkg.context_used,
        "modelProvider": trace.get("finalProvider", "unknown"),
        "model": trace.get("finalModel", trace.get("finalProvider", "")),
        "aiTrace": trace,
        "recommendedLabel": routing.recommended_label,
        "recommendedReason": routing.recommended_reason,
        "trace": trace,
    }

    hist_payload = {
        **result,
        "contextUsed": pkg.context_used.model_dump(by_alias=True, mode="json") if pkg.context_used else None,
    }
    hist = await _save_history(
        db,
        client_id=client_id,
        user_id=user_id,
        kind="text",
        content_type=resolved,
        input_data={"topic": topic, "context": context, "platform": platform, "kind": resolved},
        output_data=hist_payload,
    )
    result["historyId"] = str(hist.inserted_id)
    return result


async def quick_edit_content(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    text: str,
    action: str,
    tone: str = "",
    target_lang: str = "",
    team_id,
    user_id=None,
) -> dict[str, Any]:
    """Shorter, longer, tone change, or translate."""
    pkg = await prepare_client_ai(db, client_id)
    system = build_client_system(ROLE_STUDIO, pkg)

    if action.startswith("translate"):
        lang = target_lang or action.replace("translate_", "") or "hi"
        translated, trace = await translate_content(
            db,
            text=text,
            source_lang="en",
            target_lang=lang,
            client_id=client_id,
            team_id=team_id,
            user_id=user_id,
        )
        return {
            "output": translated,
            "variants": [],
            "modelProvider": trace.get("finalProvider", "unknown"),
            "model": trace.get("finalModel", ""),
            "action": action,
        }

    action_prompts = {
        "shorter": "Make this significantly shorter while keeping key messages and brand voice. Return ONLY the edited text.",
        "longer": "Expand with more detail, examples, and brand-specific points. Return ONLY the edited text.",
        "change_tone": f"Rewrite with a {tone or 'friendlier, conversational'} tone. Keep facts accurate. Return ONLY the edited text.",
    }
    instruction = action_prompts.get(action, action_prompts["change_tone"])
    edited, trace = await cascade_generate_text(
        db,
        f"{instruction}\n\n---\n{text}",
        system=system,
        max_tokens=min(2500, len(text) * 2 + 400),
        feature="studio_edit",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )
    return {
        "output": edited.strip(),
        "variants": [],
        "modelProvider": trace.get("finalProvider", "unknown"),
        "model": trace.get("finalModel", ""),
        "action": action,
    }


async def enhance_image_prompt(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    brief: str,
    style: str = "",
    team_id,
    user_id=None,
) -> dict[str, Any]:
    """Rewrite rough idea into a strong brand-aware image prompt."""
    pkg = await prepare_client_ai(db, client_id)
    system = build_client_system(ROLE_STUDIO, pkg)
    style_hint = STYLE_SUFFIXES.get(style, style)
    from app.services.brand_context import format_brand_context, get_brand_kit

    kit = await get_brand_kit(db, client_id)
    brand_block = format_brand_context(kit)

    data, trace = await cascade_generate_json(
        db,
        f"Rough idea: {brief}\nStyle hint: {style_hint or 'on-brand'}\n{brand_block}\n\n"
        "Rewrite into a detailed image generation prompt using brand colors (hex), mood, and style. "
        'Return JSON: {{"prompt":"...","negativePrompt":"things to avoid"}}',
        system=system,
        max_tokens=600,
        feature="image_gen",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )
    return {
        "prompt": data.get("prompt", brief),
        "negativePrompt": data.get("negativePrompt", ""),
        "modelProvider": trace.get("finalProvider", "unknown"),
        "model": trace.get("finalModel", ""),
    }


async def list_history(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    q: str = "",
    kind: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    query: dict[str, Any] = {"clientId": parse_object_id(client_id)}
    if kind:
        query["kind"] = kind
    if q:
        query["$or"] = [
            {"contentType": {"$regex": q, "$options": "i"}},
            {"outputData.output": {"$regex": q, "$options": "i"}},
            {"outputData.caption": {"$regex": q, "$options": "i"}},
        ]
    cursor = db.studio_generations.find(query).sort("createdAt", -1).limit(limit)
    docs = await cursor.to_list(limit)
    for d in docs:
        d["_id"] = str(d["_id"])
        d["clientId"] = str(d["clientId"])
    return docs


async def toggle_favorite(db: AsyncIOMotorDatabase, history_id: str, favorite: bool) -> None:
    await db.studio_generations.update_one(
        {"_id": parse_object_id(history_id)},
        {"$set": {"favorite": favorite, "updatedAt": utc_now()}},
    )


async def list_templates(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    team_id,
) -> list[dict[str, Any]]:
    custom = await db.studio_templates.find(
        {"$or": [{"clientId": parse_object_id(client_id)}, {"teamId": team_id, "shared": True}]}
    ).sort("createdAt", -1).to_list(100)
    out = [{"id": f"starter-{i}", "starter": True, **t} for i, t in enumerate(STARTER_TEMPLATES)]
    for d in custom:
        d["_id"] = str(d["_id"])
        d["id"] = str(d["_id"])
        out.append(d)
    return out


async def save_template(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    team_id,
    user_id,
    name: str,
    kind: str,
    settings: dict[str, Any],
) -> dict[str, Any]:
    doc = {
        "clientId": parse_object_id(client_id),
        "teamId": team_id,
        "name": name,
        "kind": kind,
        "settings": settings,
        "shared": False,
        "createdBy": user_id,
        "createdAt": utc_now(),
    }
    result = await db.studio_templates.insert_one(doc)
    doc["_id"] = str(result.inserted_id)
    doc["id"] = doc["_id"]
    return doc


async def send_to_proposal(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    destination: str,
    content: str,
    asset_ids: list[str] | None,
    user: dict,
) -> dict[str, Any]:
    """Create draft proposal for email/social/calendar — requires approval to send."""
    kind_map = {
        "email": ("draft_email_content", "Attach to email campaign"),
        "social": ("draft_social_post", "Attach to social post"),
        "calendar": ("draft_content_calendar", "Add to content calendar"),
    }
    kind, label = kind_map.get(destination, ("draft_studio_content", "Studio content draft"))
    doc = await create_proposal(
        db,
        client_id=client_id,
        kind=kind,
        label=label,
        payload={"content": content, "assetIds": asset_ids or []},
        user=user,
        source="studio",
    )
    doc["_id"] = str(doc["_id"])
    return doc


async def batch_generate_captions(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    topics: list[str],
    platform: str,
    team_id,
    user_id=None,
) -> list[dict[str, Any]]:
    results = []
    for topic in topics[:7]:
        if not topic.strip():
            continue
        item = await generate_studio_content(
            db,
            client_id=client_id,
            kind="social_caption",
            topic=topic.strip(),
            platform=platform,
            team_id=team_id,
            user_id=user_id,
        )
        results.append(item)
    return results


def build_image_zip(image_bytes_list: list[tuple[str, bytes]]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in image_bytes_list:
            zf.writestr(name, data)
    return buf.getvalue()


async def _save_history(
    db: AsyncIOMotorDatabase,
    *,
    client_id: str,
    user_id,
    kind: str,
    content_type: str,
    input_data: dict,
    output_data: dict,
) -> Any:
    doc = {
        "clientId": parse_object_id(client_id),
        "kind": kind,
        "contentType": content_type,
        "inputData": input_data,
        "outputData": output_data,
        "favorite": False,
        "createdBy": user_id,
        "createdAt": utc_now(),
    }
    return await db.studio_generations.insert_one(doc)


def export_text_content(content: str, fmt: str) -> tuple[bytes, str, str]:
    """Return (bytes, mime_type, filename)."""
    if fmt == "md":
        return content.encode("utf-8"), "text/markdown", "studio-export.md"
    if fmt == "json":
        payload = json.dumps({"content": content}, indent=2)
        return payload.encode("utf-8"), "application/json", "studio-export.json"
    return content.encode("utf-8"), "text/plain", "studio-export.txt"
