"""Auto-generated capabilities registry from wired tools, features, and providers."""

from __future__ import annotations

from typing import Any

from app.config import settings
from app.services.ai_features import FEATURE_REGISTRY, mode_label
from app.services.ai_providers.registry import provider_status_table
from app.services.ai_tool_registry import TOOL_SPECS, role_allows

SUPPORTED_CONTENT_TYPES = [
    "email copy",
    "social posts & captions",
    "landing page copy",
    "SEO keywords & GBP posts",
    "WhatsApp/SMS broadcasts (draft)",
    "invoices & tasks (draft)",
    "images (Studio)",
    "reports & briefings",
    "CRM summaries",
    "review replies (draft)",
]

SUPPORTED_LANGUAGES = [
    "English (primary)",
    "Hindi (translate/localize)",
    "Gujarati (translate/localize)",
]

KNOWN_LIMITATIONS = [
    "Cannot send emails, post to social, charge invoices, or spend ad budget without human approval.",
    "Cannot make phone calls or send SMS/WhatsApp directly — only drafts proposals for approval.",
    "Not a standalone foundation model — answers use Novaro Brain knowledge, persistent memory, and an AI provider cascade.",
    "Cannot access clients or data outside your team RBAC scope.",
    "Cannot browse the live web without the search_web tool (results may be cached in Brain).",
    "Cannot train or fine-tune underlying LLM weights — learning happens via Brain feedback and document ingestion.",
]


def build_capabilities_registry(user: dict | None = None) -> dict[str, Any]:
    """Build registry from real wired tools, features, and configured providers."""
    tools: list[dict[str, Any]] = []
    for spec in TOOL_SPECS:
        if user and not role_allows(user, spec.min_role):
            continue
        tools.append(
            {
                "name": spec.name,
                "description": spec.description,
                "category": spec.category,
                "requiresClient": spec.requires_client,
                "minRole": spec.min_role,
            }
        )

    features = [
        {
            "key": f.key,
            "label": f.label,
            "category": f.category,
            "mode": f.default_mode,
            "modeLabel": mode_label(f.default_mode),
            "endpoint": f.endpoint,
            "description": f.description or f.label,
        }
        for f in FEATURE_REGISTRY
    ]

    providers_raw = provider_status_table()
    providers = [
        {
            "id": p.get("id"),
            "label": p.get("label"),
            "status": p.get("status"),
            "configured": p.get("status") == "LIVE",
        }
        for p in providers_raw
        if p.get("kind") in ("text", "image", "video", "embed")
    ]

    read_tools = [t["name"] for t in tools if t["category"] == "read"]
    draft_tools = [t["name"] for t in tools if t["category"] == "draft"]

    return {
        "identity": {
            "name": "Novaro AI",
            "description": (
                "Agency marketing command center — Brain knowledge layer, persistent memory, "
                "and tool-use agent over a multi-provider AI cascade (not a standalone foundation model)."
            ),
            "brainEnabled": settings.brain_enabled,
            "confidenceThreshold": settings.brain_confidence_threshold,
        },
        "tools": tools,
        "toolCounts": {"read": len(read_tools), "draft": len(draft_tools), "total": len(tools)},
        "readTools": read_tools,
        "draftTools": draft_tools,
        "features": features,
        "featureCount": len(features),
        "providers": providers,
        "liveProviderCount": sum(1 for p in providers if p["configured"]),
        "contentTypes": SUPPORTED_CONTENT_TYPES,
        "languages": SUPPORTED_LANGUAGES,
        "limitations": KNOWN_LIMITATIONS,
        "approvalGated": [
            "propose_email_campaign",
            "propose_social_post",
            "propose_social_posts",
            "propose_whatsapp_broadcast",
            "propose_invoice",
            "propose_task",
        ],
    }


def has_capability(capability_query: str, user: dict | None = None) -> dict[str, Any]:
    """Check if a claimed capability exists in the registry."""
    q = capability_query.lower().strip()
    registry = build_capabilities_registry(user)

    matched_tools = [t for t in registry["tools"] if q in t["name"].lower() or q in t["description"].lower()]
    matched_features = [
        f for f in registry["features"]
        if q in f["key"].lower() or q in f["label"].lower() or q in (f.get("description") or "").lower()
    ]

    false_claims = {
        "phone call": "Making phone calls",
        "auto send": "Sending without approval",
        "auto post": "Publishing social posts without approval",
        "fine-tune": "Fine-tuning LLM weights",
        "foundation model": "Being a standalone foundation model",
    }
    for needle, label in false_claims.items():
        if needle in q:
            return {
                "hasCapability": False,
                "reason": f"Novaro AI does not support {label}.",
                "matchedTools": [],
                "matchedFeatures": [],
            }

    has = bool(matched_tools or matched_features)
    return {
        "hasCapability": has,
        "matchedTools": [t["name"] for t in matched_tools],
        "matchedFeatures": [f["key"] for f in matched_features],
        "reason": "" if has else "No matching tool or feature in the wired registry.",
    }
