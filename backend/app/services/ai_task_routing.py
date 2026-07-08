"""Per-task best-AI routing — recommended models, draft order, and reasons."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

CascadeModeStr = Literal["draft+finalize", "claude-only", "free-only"]

# Draft provider priority per feature (first available wins in fallback)
TASK_DRAFT_PROVIDERS: dict[str, list[str]] = {
    "studio": ["groq", "gemini", "bedrock", "huggingface_text"],
    "email": ["groq", "gemini", "bedrock"],
    "social": ["groq", "gemini"],
    "seo": ["gemini", "groq", "bedrock"],
    "chat": ["bedrock", "claude"],
    "strategy": ["bedrock", "claude"],
    "crm_summarize": ["groq", "gemini"],
    "data_query": ["gemini", "groq", "bedrock"],
    "transcribe": ["groq"],
    "image_gen": ["bedrock", "pollinations", "huggingface", "cloudflare"],
    "generic": ["groq", "gemini", "bedrock", "huggingface_text", "openrouter"],
}

TASK_RECOMMENDATIONS: dict[str, dict[str, str]] = {
    "studio": {
        "draft": "groq",
        "finalize": "bedrock",
        "label": "Groq Llama",
        "reason": "Fast drafts for captions & copy; Bedrock polishes brand voice",
    },
    "email": {
        "draft": "gemini",
        "finalize": "bedrock",
        "label": "Gemini Flash",
        "reason": "Strong long-form structure; Bedrock finalizes tone",
    },
    "social": {
        "draft": "groq",
        "finalize": "bedrock",
        "label": "Groq",
        "reason": "Quick, punchy social drafts at low cost",
    },
    "seo": {
        "draft": "gemini",
        "finalize": "bedrock",
        "label": "Gemini",
        "reason": "Good keyword density and meta descriptions",
    },
    "chat": {
        "draft": "bedrock",
        "finalize": "bedrock",
        "label": "Bedrock Nova",
        "reason": "High-stakes strategy needs premium reasoning",
    },
    "strategy": {
        "draft": "bedrock",
        "finalize": "claude",
        "label": "Bedrock / Claude",
        "reason": "Money & planning decisions — premium models only",
    },
    "crm_summarize": {
        "draft": "groq",
        "finalize": "groq",
        "label": "Groq",
        "reason": "Routine CRM summaries — free-only is enough",
    },
    "data_query": {
        "draft": "gemini",
        "finalize": "bedrock",
        "label": "Gemini → Bedrock",
        "reason": "Structured data answers with verified finalize",
    },
    "transcribe": {
        "draft": "groq",
        "finalize": "groq",
        "label": "Groq Whisper",
        "reason": "Free speech-to-text",
    },
    "image_gen": {
        "draft": "bedrock",
        "finalize": "pollinations",
        "label": "Titan → Pollinations",
        "reason": "Titan when enabled; Pollinations always renders",
    },
    "generic": {
        "draft": "groq",
        "finalize": "bedrock",
        "label": "Groq → Bedrock",
        "reason": "Balanced cost and quality",
    },
}


@dataclass(frozen=True)
class TaskRouting:
    feature: str
    recommended_label: str
    recommended_reason: str
    draft_providers: tuple[str, ...]
    default_mode: CascadeModeStr
    image_chain: tuple[str, ...] | None = None


def get_task_routing(feature: str) -> TaskRouting:
    from app.services.ai_features import get_feature_spec

    spec = get_feature_spec(feature)
    default_mode: CascadeModeStr = spec.default_mode if spec else "draft+finalize"  # type: ignore[assignment]
    rec = TASK_RECOMMENDATIONS.get(feature) or TASK_RECOMMENDATIONS["generic"]
    drafts = TASK_DRAFT_PROVIDERS.get(feature) or TASK_DRAFT_PROVIDERS["generic"]
    image_chain = None
    if feature == "image_gen" or (spec and spec.category == "image"):
        image_chain = tuple(TASK_DRAFT_PROVIDERS["image_gen"])
    return TaskRouting(
        feature=feature,
        recommended_label=rec["label"],
        recommended_reason=rec["reason"],
        draft_providers=tuple(drafts),
        default_mode=default_mode,
        image_chain=image_chain,
    )


def provider_display_name(provider: str) -> str:
    names = {
        "bedrock": "AWS Bedrock Nova",
        "claude": "Claude",
        "groq": "Groq Llama",
        "gemini": "Gemini Flash",
        "huggingface_text": "Hugging Face",
        "openrouter": "OpenRouter",
        "pollinations": "Pollinations",
        "huggingface": "Hugging Face Image",
        "cloudflare": "Cloudflare",
        "cache": "Cache",
    }
    return names.get(provider, provider.title())
