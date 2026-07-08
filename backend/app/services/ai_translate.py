"""Translation / localization — free model with optional Claude verification."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.ai_cascade import cascade_generate_text
from app.services.ai_client_context import prepare_client_ai, build_client_system, CLIENT_AWARE_RULES

SUPPORTED_LANGS = ("en", "hi", "gu", "mr", "ta", "te", "bn", "kn", "pa")

LANG_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "gu": "Gujarati",
    "mr": "Marathi",
    "ta": "Tamil",
    "te": "Telugu",
    "bn": "Bengali",
    "kn": "Kannada",
    "pa": "Punjabi",
}


async def translate_content(
    db: AsyncIOMotorDatabase,
    *,
    text: str,
    source_lang: str,
    target_lang: str,
    client_id: str | None,
    team_id,
    user_id=None,
    claude_check: bool = False,
) -> tuple[str, dict]:
    """Translate text; use translate_finalize when claude_check for client-facing copy."""
    src = LANG_NAMES.get(source_lang, source_lang)
    tgt = LANG_NAMES.get(target_lang, target_lang)
    feature = "translate_finalize" if claude_check else "translate"

    system = CLIENT_AWARE_RULES.strip()
    if client_id:
        pkg = await prepare_client_ai(db, client_id, include_metrics=False, include_activity=False)
        system = build_client_system("", pkg)

    prompt = (
        f"Translate the following from {src} to {tgt}.\n"
        "Preserve brand terms, ₹ amounts, and product names. Natural Indian-market phrasing.\n"
        "Return ONLY the translated text — no quotes or commentary.\n\n"
        f"{text}"
    )
    return await cascade_generate_text(
        db,
        prompt,
        system=system,
        max_tokens=min(2000, len(text) * 3 + 200),
        feature=feature,
        team_id=team_id,
        client_id=client_id,
        user_id=user_id,
    )
