"""Full catalog of AI providers, creation types, and capabilities."""

from __future__ import annotations

from app.config import settings
from app.models.ai_capabilities import (
    AICapabilityItem,
    AICreationType,
    AIOptionsCatalog,
    AIProviderOption,
)
from app.services.ai_features import FEATURE_REGISTRY, mode_label
from app.services.ai_providers.registry import provider_status_table


# Env keys + dashboard links for each provider (from SECRETS.md)
PROVIDER_CATALOG: tuple[dict, ...] = (
    {
        "id": "bedrock",
        "label": "AWS Bedrock (Nova / Titan)",
        "kind": "text",
        "tier": "free",
        "env_keys": ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"],
        "model_env": "BEDROCK_MODEL_ID",
        "default_model": "amazon.nova-lite-v1:0",
        "dashboard_url": "https://console.aws.amazon.com/bedrock/",
        "keyless": False,
        "powers": ["Primary text for all pages", "Chat", "Draft + finalize", "Images (Titan)"],
        "extra_env": ["BEDROCK_REGION", "BEDROCK_IMAGE_MODEL_ID", "BEDROCK_PREFER_OVER_CLAUDE"],
    },
    {
        "id": "claude",
        "label": "Anthropic Claude",
        "kind": "text",
        "tier": "premium",
        "env_keys": ["ANTHROPIC_API_KEY"],
        "model_env": "ANTHROPIC_MODEL",
        "default_model": "claude-sonnet-4-6",
        "dashboard_url": "https://console.anthropic.com/settings/keys",
        "keyless": False,
        "powers": ["High-stakes strategy", "Chat", "Finalize polish on drafts"],
    },
    {
        "id": "gemini",
        "label": "Google Gemini",
        "kind": "text",
        "tier": "free",
        "env_keys": ["GEMINI_API_KEY", "GOOGLE_AI_API_KEY"],
        "model_env": "GEMINI_MODEL",
        "default_model": "gemini-2.0-flash",
        "dashboard_url": "https://aistudio.google.com/apikey",
        "keyless": False,
        "powers": ["Draft text", "Summaries", "Free-only tasks"],
    },
    {
        "id": "groq",
        "label": "Groq (Llama + Whisper)",
        "kind": "text",
        "tier": "free",
        "env_keys": ["GROQ_API_KEY"],
        "model_env": "GROQ_MODEL",
        "default_model": "llama-3.3-70b-versatile",
        "dashboard_url": "https://console.groq.com/keys",
        "keyless": False,
        "powers": ["Draft text", "Speech-to-text (GROQ_WHISPER_MODEL)"],
        "extra_env": ["GROQ_WHISPER_MODEL"],
    },
    {
        "id": "huggingface_text",
        "label": "Hugging Face Router (Kimi, etc.)",
        "kind": "text",
        "tier": "free",
        "env_keys": ["HUGGINGFACE_API_KEY", "HF_TOKEN"],
        "model_env": "HUGGINGFACE_TEXT_MODEL",
        "default_model": "moonshotai/Kimi-K2-Instruct-0905",
        "dashboard_url": "https://huggingface.co/settings/tokens",
        "keyless": False,
        "powers": ["Draft text via router.huggingface.co/v1"],
    },
    {
        "id": "openrouter",
        "label": "OpenRouter",
        "kind": "text",
        "tier": "free",
        "env_keys": ["OPENROUTER_API_KEY"],
        "model_env": "OPENROUTER_MODEL",
        "default_model": "meta-llama/llama-3.3-70b-instruct:free",
        "dashboard_url": "https://openrouter.ai/keys",
        "keyless": False,
        "powers": ["Draft text fallback", "Free :free models"],
    },
    {
        "id": "pollinations",
        "label": "Pollinations (keyless)",
        "kind": "image",
        "tier": "free",
        "env_keys": [],
        "model_env": "",
        "default_model": "pollinations.ai",
        "dashboard_url": "https://pollinations.ai",
        "keyless": True,
        "powers": ["Create images — always tried first"],
    },
    {
        "id": "huggingface",
        "label": "Hugging Face (FLUX images)",
        "kind": "image",
        "tier": "free",
        "env_keys": ["HUGGINGFACE_API_KEY", "HF_TOKEN"],
        "model_env": "HUGGINGFACE_IMAGE_MODEL",
        "default_model": "black-forest-labs/FLUX.1-dev",
        "dashboard_url": "https://huggingface.co/settings/tokens",
        "keyless": False,
        "powers": ["Create images via InferenceClient"],
        "extra_env": ["HUGGINGFACE_INFERENCE_PROVIDER"],
    },
    {
        "id": "cloudflare",
        "label": "Cloudflare Workers AI",
        "kind": "image",
        "tier": "free",
        "env_keys": ["CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"],
        "model_env": "CLOUDFLARE_IMAGE_MODEL",
        "default_model": "@cf/black-forest-labs/flux-1-schnell",
        "dashboard_url": "https://dash.cloudflare.com",
        "keyless": False,
        "powers": ["Create images fallback"],
    },
)

CREATION_TYPES: tuple[dict, ...] = (
    {
        "id": "text",
        "label": "Generate & edit text",
        "description": "Emails, social, SEO, CRM summaries, translations, strategy",
        "example": "Write email copy, social week plan, landing page",
    },
    {
        "id": "image",
        "label": "Create images",
        "description": "Studio image generation with brand-aware prompts",
        "example": "POST /api/ai/studio/generate-image",
    },
    {
        "id": "audio",
        "label": "Speech to text",
        "description": "Transcribe voice notes and calls",
        "example": "POST /api/ai/transcribe (Groq Whisper)",
    },
    {
        "id": "vision",
        "label": "Describe images",
        "description": "Alt text and asset vision for brand library",
        "example": "POST /api/ai/assets/alt-text",
    },
    {
        "id": "chat",
        "label": "Interactive chat",
        "description": "AI Strategist and command bar",
        "example": "POST /api/ai/chat",
    },
    {
        "id": "data",
        "label": "Ask your data",
        "description": "Smart search over client metrics and CRM",
        "example": "POST /api/ai/query-data",
    },
)


def _provider_status_map() -> dict[str, str]:
    return {r["provider"]: r["status"] for r in provider_status_table()}


def _configured(provider_id: str) -> bool:
    cfg = settings
    checks = {
        "bedrock": cfg.bedrock_configured,
        "claude": cfg.anthropic_configured,
        "gemini": cfg.gemini_configured,
        "groq": cfg.groq_configured,
        "huggingface_text": cfg.huggingface_configured,
        "huggingface": cfg.huggingface_configured,
        "openrouter": cfg.openrouter_configured,
        "pollinations": lambda: True,
        "cloudflare": cfg.cloudflare_ai_configured,
    }
    fn = checks.get(provider_id)
    return fn() if fn else False


def _creation_kind_for_feature(key: str, category: str) -> str:
    if key == "image_gen":
        return "image"
    if key == "transcribe":
        return "audio"
    if key in ("alt_text", "asset_vision"):
        return "vision"
    if key in ("chat", "assistant_command"):
        return "chat"
    if key in ("data_query",):
        return "data"
    return "text"


MODEL_SETTING_ATTR: dict[str, str] = {
    "ANTHROPIC_MODEL": "anthropic_model",
    "BEDROCK_MODEL_ID": "bedrock_model_id",
    "GEMINI_MODEL": "gemini_model",
    "GROQ_MODEL": "groq_model",
    "HUGGINGFACE_TEXT_MODEL": "huggingface_text_model",
    "HUGGINGFACE_IMAGE_MODEL": "huggingface_image_model",
    "OPENROUTER_MODEL": "openrouter_model",
    "CLOUDFLARE_IMAGE_MODEL": "cloudflare_image_model",
}


def build_ai_options_catalog() -> AIOptionsCatalog:
    status_map = _provider_status_map()
    providers: list[AIProviderOption] = []

    for p in PROVIDER_CATALOG:
        pid = p["id"]
        live = status_map.get(pid, "MOCK")
        if p.get("keyless"):
            live = "LIVE"
        elif _configured(pid):
            live = "LIVE"
        else:
            live = "MOCK"

        env_required = list(p["env_keys"])
        env_required.extend(p.get("extra_env") or [])

        model_env = p.get("model_env") or ""
        current_model = None
        if model_env:
            attr = MODEL_SETTING_ATTR.get(model_env, model_env.lower())
            current_model = getattr(settings, attr, None) or p.get("default_model")

        providers.append(
            AIProviderOption(
                id=pid,
                label=p["label"],
                kind=p["kind"],
                tier=p["tier"],
                status=live,
                envKeys=env_required,
                modelEnv=model_env or None,
                currentModel=current_model,
                defaultModel=p.get("default_model"),
                dashboardUrl=p.get("dashboard_url"),
                keyless=bool(p.get("keyless")),
                powers=list(p.get("powers") or []),
            )
        )

    capabilities: list[AICapabilityItem] = []
    for spec in FEATURE_REGISTRY:
        kind = _creation_kind_for_feature(spec.key, spec.category)
        endpoint = spec.endpoint or f"/ai/{spec.key.replace('_', '-')}"
        if not endpoint.startswith("/api"):
            endpoint = f"/api{endpoint}" if endpoint.startswith("/") else f"/api/ai/{spec.key}"

        capabilities.append(
            AICapabilityItem(
                id=spec.key,
                label=spec.label,
                creationKind=kind,
                category=spec.category,
                defaultMode=spec.default_mode,
                modeLabel=mode_label(spec.default_mode),
                endpoint=endpoint,
                method="POST",
                description=spec.description or f"AI {spec.label.lower()}",
            )
        )

    creation_types = [
        AICreationType(
            id=c["id"],
            label=c["label"],
            description=c["description"],
            example=c["example"],
            capabilityCount=sum(1 for cap in capabilities if cap.creation_kind == c["id"]),
        )
        for c in CREATION_TYPES
    ]

    live_providers = sum(1 for p in providers if p.status == "LIVE")
    env_checklist = _env_checklist()

    return AIOptionsCatalog(
        providers=providers,
        creationTypes=creation_types,
        capabilities=capabilities,
        envChecklist=env_checklist,
        summary={
            "providerCount": len(providers),
            "liveProviders": live_providers,
            "capabilityCount": len(capabilities),
            "textProvidersLive": sum(
                1 for p in providers if p.kind == "text" and p.status == "LIVE"
            ),
            "imageProvidersLive": sum(
                1 for p in providers if p.kind == "image" and p.status == "LIVE"
            ),
        },
    )


def _env_checklist() -> list[dict[str, str]]:
    """All env vars needed for full AI stack — with current configured state."""
    items = [
        ("ANTHROPIC_API_KEY", settings.anthropic_configured()),
        ("GEMINI_API_KEY", settings.gemini_configured()),
        ("GROQ_API_KEY", settings.groq_configured()),
        ("HUGGINGFACE_API_KEY / HF_TOKEN", settings.huggingface_configured()),
        ("OPENROUTER_API_KEY", settings.openrouter_configured()),
        ("CLOUDFLARE_API_TOKEN + CLOUDFLARE_ACCOUNT_ID", settings.cloudflare_ai_configured()),
        ("Pollinations", True),
    ]
    return [
        {
            "envKey": key,
            "status": "LIVE" if ok else "MOCK",
            "requiredFor": _env_purpose(key),
        }
        for key, ok in items
    ]


def _env_purpose(key: str) -> str:
    purposes = {
        "ANTHROPIC_API_KEY": "Premium text, chat, finalize",
        "GEMINI_API_KEY": "Free draft text",
        "GROQ_API_KEY": "Free draft text + transcribe",
        "HUGGINGFACE_API_KEY / HF_TOKEN": "Free draft text + create images",
        "OPENROUTER_API_KEY": "Free draft fallback",
        "CLOUDFLARE_API_TOKEN + CLOUDFLARE_ACCOUNT_ID": "Create images fallback",
        "Pollinations": "Create images (no key)",
    }
    return purposes.get(key, "AI provider")
