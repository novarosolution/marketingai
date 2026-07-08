"""Quick transforms on chat messages — shorter, longer, tone, translate."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

TRANSFORM_PROMPTS = {
    "shorter": "Rewrite shorter (max 60% length). Keep facts and markdown structure. Output text only.",
    "longer": "Expand with useful detail and examples. Keep clean markdown. Output text only.",
    "professional": "Rewrite in a professional, polished tone. Output text only.",
    "friendly": "Rewrite in a warm, friendly tone. Output text only.",
    "change_tone": "Rewrite in the requested tone. Keep facts and markdown. Output text only.",
    "translate_hi": "Translate to Hindi (Devanagari). Keep brand names. Output text only.",
    "translate_gu": "Translate to Gujarati. Keep brand names. Output text only.",
    "regenerate": "Rewrite with a fresh angle; same intent and length tier. Output text only.",
}


async def transform_message(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    client_id: str | None,
    user_id,
    text: str,
    action: str,
    tone: str | None = None,
) -> tuple[str, dict]:
    from app.services.ai_cascade import cascade_generate_text
    from app.services.ai_client_context import prepare_client_ai, build_client_system, ROLE_COPY
    from app.services.ai_output import polish_ai_output
    from app.services.ai_settings_service import get_team_ai_settings

    instruction = TRANSFORM_PROMPTS.get(action, TRANSFORM_PROMPTS["regenerate"])
    if action == "change_tone" and tone:
        instruction = f"Rewrite in this tone: {tone.strip()}. Keep facts and markdown structure. Output text only."

    ai_tone = (await get_team_ai_settings(db, team_id)).ai_tone
    pkg = await prepare_client_ai(db, client_id) if client_id else None
    system = build_client_system(ROLE_COPY, pkg, tone=ai_tone, feature="chat") if pkg else ROLE_COPY

    prompt = f"""Original:
---
{text[:6000]}
---

{instruction}"""

    result, trace = await cascade_generate_text(
        db,
        prompt,
        system=system,
        max_tokens=2000,
        feature="chat",
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
        skip_brain=True,
        force_mode="free-only",
    )
    return polish_ai_output(result.strip()), trace
