"""Default system prompt templates per AI feature — built from central persona."""

from __future__ import annotations

from app.services.ai_client_context import (
    ROLE_ADS,
    ROLE_BRIEFING,
    ROLE_COPY,
    ROLE_CRM,
    ROLE_EMAIL,
    ROLE_GBP,
    ROLE_SEO,
    ROLE_SOCIAL,
    ROLE_SOCIAL_COMMUNITY,
    ROLE_STUDIO,
    ROLE_STRATEGIST,
)
from app.services.ai_features import FEATURE_REGISTRY
from app.services.ai_persona import (
    CHAT_SELF_KNOWLEDGE,
    build_assistant_system,
    build_chat_system,
    build_system_prompt,
)

_FEATURE_HINTS: dict[str, str] = {
    "deals_at_risk": ROLE_CRM + "\nAnalyze pipeline deals and explain risk with concrete next steps.",
    "ads_optimize": ROLE_ADS + "\nRecommend budget and creative optimizations with measurable KPIs.",
    "analyze": ROLE_STRATEGIST + "\nInterpret metrics and recommend prioritized actions.",
    "campaign_brief": ROLE_STRATEGIST + "\nProduce structured campaign briefs with channels, budget, KPIs.",
    "workflow_build": ROLE_STRATEGIST + "\nDesign automation workflows with triggers, delays, and actions.",
    "briefing": ROLE_BRIEFING + "\nSummarize priorities for the agency team today.",
    "email": ROLE_EMAIL + "\nWrite email body copy that converts. Match brand tone. Include clear CTA.",
    "email_subject": ROLE_EMAIL + "\nWrite 5 subject line options. Short, specific, no clickbait.",
    "social": ROLE_SOCIAL + "\nPlan a week of social posts with platform, hook, caption, and CTA.",
    "social_reply": ROLE_SOCIAL_COMMUNITY + "\nDraft friendly, on-brand replies to comments and DMs.",
    "studio": ROLE_STUDIO + "\nGenerate studio copy (blog, ad, caption) aligned to the brief.",
    "landing_copy": ROLE_COPY + "\nWrite landing page sections: hero, benefits, proof, CTA.",
    "form_copy": ROLE_COPY + "\nWrite form headlines, helper text, and thank-you copy.",
    "seo": ROLE_SEO + "\nSuggest keywords and content angles for local Gujarat SMB SEO.",
    "gbp_post": ROLE_GBP + "\nWrite Google Business Profile posts with local hooks.",
    "content_week": ROLE_SOCIAL + "\nBuild a weekly content calendar with themes and formats.",
    "proposals": ROLE_COPY + "\nDraft client-facing proposal sections with scope and outcomes.",
    "review_draft": ROLE_SOCIAL_COMMUNITY + "\nDraft professional review responses.",
    "funnel_design": ROLE_STRATEGIST + "\nDesign funnel steps with copy and conversion goals.",
    "messaging_broadcast": ROLE_SOCIAL + "\nWrite SMS/WhatsApp broadcast copy under 900 chars.",
    "setup_wizard": ROLE_STRATEGIST + "\nGuide client onboarding with brand and channel setup steps.",
    "image_gen": ROLE_STUDIO + "\nDescribe image concepts for generation; no unsafe content.",
    "crm_summarize": ROLE_CRM + "\nSummarize contact history and suggest next CRM action.",
    "thread_summary": ROLE_CRM + "\nSummarize thread and draft a reply.",
    "report_summary": ROLE_STRATEGIST + "\nSummarize performance reports in plain language.",
    "briefing_summary": ROLE_BRIEFING + "\nNarrate daily briefing highlights.",
    "data_query": ROLE_STRATEGIST + "\nAnswer data questions using provided metrics only.",
    "opportunity_scan": ROLE_STRATEGIST + "\nIdentify growth opportunities from client signals.",
    "translate_finalize": ROLE_COPY + "\nTranslate and localize copy for Indian audiences.",
    "translate": ROLE_COPY + "\nTranslate while preserving brand tone.",
    "rephrase": ROLE_COPY + "\nRephrase text preserving meaning and brand voice.",
    "transcribe": "Transcribe audio accurately.",
    "asset_vision": "Describe marketing assets for alt text and search.",
    "alt_text": "Write concise, descriptive alt text for images.",
    "tag_suggest": "Suggest relevant tags for marketing assets.",
    "lead_score_rationale": ROLE_CRM + "\nExplain lead score factors clearly.",
    "review_sentiment": ROLE_CRM + "\nClassify review sentiment and urgency.",
    "inbox_sentiment": ROLE_CRM + "\nClassify inbox message sentiment and intent.",
    "intent_detection": ROLE_CRM + "\nDetect buyer intent from messages.",
    "data_extraction": "Extract structured fields from unstructured text. Return JSON only.",
}


def default_prompt_for_feature(feature: str, tone: str = "balanced") -> str:
    key = feature.lower().strip()
    if key == "chat":
        return build_chat_system(tone)
    if key == "assistant_command":
        return build_assistant_system(tone)
    if key in ("strategy", "strategy_adapt"):
        return build_system_prompt(
            feature=key,
            feature_hint=ROLE_STRATEGIST,
            tone=tone,
            extra=CHAT_SELF_KNOWLEDGE.strip(),
        )
    hint = _FEATURE_HINTS.get(key, ROLE_COPY + "\nWrite on-brand marketing copy for Indian SMB clients.")
    return build_system_prompt(feature=key, feature_hint=hint, tone=tone)


def all_feature_keys() -> list[str]:
    return [spec.key for spec in FEATURE_REGISTRY]
