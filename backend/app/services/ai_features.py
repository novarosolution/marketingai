"""Central registry of every AI feature and its default cascade mode."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

CascadeModeStr = Literal["draft+finalize", "claude-only", "free-only"]

# Categories for Settings UI grouping
CATEGORY_CONTENT = "content"
CATEGORY_CRM = "crm"
CATEGORY_STRATEGY = "strategy"
CATEGORY_UTILITY = "utility"
CATEGORY_IMAGE = "image"


@dataclass(frozen=True)
class FeatureSpec:
    key: str
    label: str
    category: str
    default_mode: CascadeModeStr
    endpoint: str = ""
    description: str = ""


FEATURE_REGISTRY: tuple[FeatureSpec, ...] = (
    # ── draft+finalize ──
    FeatureSpec("email", "Email copy", CATEGORY_CONTENT, "draft+finalize", "/ai/email/write"),
    FeatureSpec("email_subject", "Email subject lines", CATEGORY_CONTENT, "draft+finalize", "/ai/email/subject-lines"),
    FeatureSpec("social", "Social posts (week plan)", CATEGORY_CONTENT, "draft+finalize", "/ai/social/week-posts"),
    FeatureSpec("social_reply", "Social comment replies", CATEGORY_CONTENT, "draft+finalize", "/ai/social/reply-comment"),
    FeatureSpec("studio", "Studio (blog, ad, caption)", CATEGORY_CONTENT, "draft+finalize", "/ai/studio/generate"),
    FeatureSpec("landing_copy", "Landing page copy", CATEGORY_CONTENT, "draft+finalize", "/ai/landing-pages/write-copy"),
    FeatureSpec("form_copy", "Form copy", CATEGORY_CONTENT, "draft+finalize", "/ai/forms/write-copy"),
    FeatureSpec("seo", "SEO keywords & content", CATEGORY_CONTENT, "draft+finalize", "/ai/seo/suggest-keywords"),
    FeatureSpec("gbp_post", "Google Business Profile posts", CATEGORY_CONTENT, "draft+finalize", "/ai/seo/gbp-post"),
    FeatureSpec("content_week", "Content week calendar", CATEGORY_CONTENT, "draft+finalize", "/ai/content-week"),
    FeatureSpec("proposals", "AI proposal copy", CATEGORY_CONTENT, "draft+finalize", "/ai/proposals"),
    FeatureSpec("review_draft", "Review reply drafts", CATEGORY_CONTENT, "draft+finalize", "/ai/reviews/draft-reply"),
    FeatureSpec("funnel_design", "Funnel design copy", CATEGORY_CONTENT, "draft+finalize", "/ai/funnels/design"),
    FeatureSpec("messaging_broadcast", "SMS/WhatsApp broadcasts", CATEGORY_CONTENT, "draft+finalize", "/ai/messaging/write-broadcast"),
    FeatureSpec("setup_wizard", "Client setup wizard", CATEGORY_CONTENT, "draft+finalize", "/clients/setup"),
    FeatureSpec("image_gen", "AI image generation", CATEGORY_IMAGE, "draft+finalize", "/ai/studio/generate-image"),
    # ── free-only ──
    FeatureSpec("crm_summarize", "CRM contact summarize", CATEGORY_CRM, "free-only", "/ai/crm/summarize-contact"),
    FeatureSpec("thread_summary", "Thread / message draft reply", CATEGORY_CRM, "free-only", "/ai/messaging/draft-reply"),
    FeatureSpec("report_summary", "Report & monthly summaries", CATEGORY_CRM, "free-only", "/ai/reports/monthly-summary"),
    FeatureSpec("briefing_summary", "Daily briefing narrative", CATEGORY_CRM, "free-only", "/ai/assistant/briefing"),
    FeatureSpec("alt_text", "Image alt text", CATEGORY_UTILITY, "free-only", "/ai/assets/alt-text"),
    FeatureSpec("tag_suggest", "Tag suggestions", CATEGORY_UTILITY, "free-only", "/ai/tags/suggest"),
    FeatureSpec("lead_score_rationale", "Lead score rationale", CATEGORY_CRM, "free-only", "/ai/crm/lead-score-rationale"),
    FeatureSpec("review_sentiment", "Review sentiment", CATEGORY_CRM, "free-only", "/ai/reviews/sentiment"),
    FeatureSpec("inbox_sentiment", "Inbox sentiment", CATEGORY_CRM, "free-only", "/ai/messaging/sentiment"),
    FeatureSpec("intent_detection", "Message intent detection", CATEGORY_CRM, "free-only", "/ai/messaging/intent"),
    FeatureSpec("data_extraction", "Form/message data extraction", CATEGORY_UTILITY, "free-only", "/ai/extract"),
    FeatureSpec("rephrase", "Quick rephrase", CATEGORY_UTILITY, "free-only"),
    FeatureSpec("translate", "Translation / localization", CATEGORY_UTILITY, "free-only", "/ai/translate"),
    FeatureSpec("transcribe", "Speech-to-text (Groq Whisper)", CATEGORY_UTILITY, "free-only", "/ai/transcribe"),
    FeatureSpec("asset_vision", "Asset vision description", CATEGORY_UTILITY, "free-only", "/assets/{id}/vision"),
    # ── draft+finalize for verified queries ──
    FeatureSpec("data_query", "Smart search / ask-your-data", CATEGORY_STRATEGY, "draft+finalize", "/ai/query-data"),
    FeatureSpec("opportunity_scan", "Weekly opportunity engine", CATEGORY_STRATEGY, "draft+finalize", "/growth/opportunities/scan"),
    FeatureSpec("translate_finalize", "Translation (Claude verified)", CATEGORY_STRATEGY, "draft+finalize", "/ai/translate"),
    # ── claude-only ──
    FeatureSpec("chat", "AI Strategist chat", CATEGORY_STRATEGY, "claude-only", "/ai/chat"),
    FeatureSpec("assistant_command", "Command bar (⌘K) agent", CATEGORY_STRATEGY, "claude-only", "/ai/assistant/command"),
    FeatureSpec("strategy", "30-day strategy", CATEGORY_STRATEGY, "claude-only", "/ai/strategy"),
    FeatureSpec("strategy_adapt", "Strategy Plan B", CATEGORY_STRATEGY, "claude-only", "/ai/strategy/adapt"),
    FeatureSpec("deals_at_risk", "Deals at risk", CATEGORY_STRATEGY, "claude-only", "/ai/crm/deals-at-risk"),
    FeatureSpec("ads_optimize", "Ad budget / spend recommendations", CATEGORY_STRATEGY, "claude-only", "/ai/ads/optimize"),
    FeatureSpec("analyze", "Metrics analyze & actions", CATEGORY_STRATEGY, "claude-only", "/ai/analyze"),
    FeatureSpec("campaign_brief", "Campaign brief", CATEGORY_STRATEGY, "claude-only", "/ai/campaign-brief"),
    FeatureSpec("workflow_build", "Workflow builder", CATEGORY_STRATEGY, "claude-only", "/ai/workflows/build"),
    FeatureSpec("briefing", "Daily briefing (Plan B)", CATEGORY_STRATEGY, "claude-only", "/ai/assistant/briefing/generate"),
)

FEATURE_KEYS: frozenset[str] = frozenset(spec.key for spec in FEATURE_REGISTRY)


def get_feature_spec(key: str) -> FeatureSpec | None:
    for spec in FEATURE_REGISTRY:
        if spec.key == key:
            return spec
    return None


def mode_label(mode: str) -> str:
    return {
        "draft+finalize": "Free draft → Claude polish",
        "free-only": "Free model only",
        "claude-only": "Claude only",
    }.get(mode, mode)
