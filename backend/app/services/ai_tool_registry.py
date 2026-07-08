"""AI tool registry — schemas, RBAC, and permission metadata."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

ToolCategory = Literal["read", "draft"]
MinRole = Literal["member", "manager", "founder"]

ROLE_LEVEL: dict[str, int] = {"member": 1, "manager": 2, "founder": 3}


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]
    category: ToolCategory
    min_role: MinRole = "member"
    requires_client: bool = False


def role_allows(user: dict, min_role: MinRole) -> bool:
    return ROLE_LEVEL.get(user.get("role", ""), 0) >= ROLE_LEVEL.get(min_role, 1)


TOOL_SPECS: list[ToolSpec] = [
    ToolSpec(
        name="list_clients",
        description="List clients in your team (id, name, industry, status).",
        input_schema={"type": "object", "properties": {}, "required": []},
        category="read",
    ),
    ToolSpec(
        name="list_crm_contacts",
        description="List CRM contacts for a client (name, email, stage, tags).",
        input_schema={
            "type": "object",
            "properties": {
                "clientId": {"type": "string"},
                "limit": {"type": "integer", "default": 20},
            },
            "required": ["clientId"],
        },
        category="read",
        requires_client=True,
    ),
    ToolSpec(
        name="list_crm_deals",
        description="List open CRM deals for a client with value, stage, probability, close date.",
        input_schema={
            "type": "object",
            "properties": {
                "clientId": {"type": "string"},
                "limit": {"type": "integer", "default": 20},
            },
            "required": ["clientId"],
        },
        category="read",
        requires_client=True,
    ),
    ToolSpec(
        name="get_deals_at_risk",
        description=(
            "Return top deals at risk (overdue close, low probability, stalled). "
            "Use before drafting re-engagement emails."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "clientId": {"type": "string"},
                "limit": {"type": "integer", "default": 5},
            },
            "required": ["clientId"],
        },
        category="read",
        requires_client=True,
    ),
    ToolSpec(
        name="get_client_metrics",
        description="Marketing metrics summary (spend, leads, ROAS, by source).",
        input_schema={
            "type": "object",
            "properties": {
                "clientId": {"type": "string"},
                "days": {"type": "integer", "default": 30},
            },
            "required": ["clientId"],
        },
        category="read",
        requires_client=True,
    ),
    ToolSpec(
        name="get_analytics_overview",
        description="Analytics KPIs for a client: leads, spend, revenue, ROAS with period deltas.",
        input_schema={
            "type": "object",
            "properties": {
                "clientId": {"type": "string"},
                "range": {"type": "string", "enum": ["7d", "30d", "90d"], "default": "30d"},
            },
            "required": ["clientId"],
        },
        category="read",
        requires_client=True,
    ),
    ToolSpec(
        name="get_ad_metrics",
        description="Paid ads performance snapshot from metrics and recent optimization insights.",
        input_schema={
            "type": "object",
            "properties": {
                "clientId": {"type": "string"},
                "days": {"type": "integer", "default": 30},
            },
            "required": ["clientId"],
        },
        category="read",
        requires_client=True,
    ),
    ToolSpec(
        name="get_seo_snapshot",
        description="SEO keywords tracked, average rank, and recent audit score if available.",
        input_schema={
            "type": "object",
            "properties": {"clientId": {"type": "string"}},
            "required": ["clientId"],
        },
        category="read",
        requires_client=True,
    ),
    ToolSpec(
        name="get_brand_profile",
        description="Client brand kit: voice, colors, fonts, do/don't say guidelines.",
        input_schema={
            "type": "object",
            "properties": {"clientId": {"type": "string"}},
            "required": ["clientId"],
        },
        category="read",
        requires_client=True,
    ),
    ToolSpec(
        name="search_brain",
        description="Search Novaro Brain stored knowledge for past answers and playbooks.",
        input_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "clientId": {"type": "string"},
            },
            "required": ["query"],
        },
        category="read",
    ),
    ToolSpec(
        name="search_web",
        description="Search the web for fresh market/industry context (cached in Brain).",
        input_schema={
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
        category="read",
    ),
    ToolSpec(
        name="compare_leads_trend",
        description="Compare leads this week vs prior week for a client.",
        input_schema={
            "type": "object",
            "properties": {"clientId": {"type": "string"}},
            "required": ["clientId"],
        },
        category="read",
        requires_client=True,
    ),
    ToolSpec(
        name="list_pending_approvals",
        description="List pending approval requests and AI proposals for a client.",
        input_schema={
            "type": "object",
            "properties": {"clientId": {"type": "string"}},
            "required": ["clientId"],
        },
        category="read",
        requires_client=True,
    ),
    ToolSpec(
        name="propose_email_campaign",
        description="Draft an email for human approval. NEVER sends automatically.",
        input_schema={
            "type": "object",
            "properties": {
                "clientId": {"type": "string"},
                "name": {"type": "string"},
                "subject": {"type": "string"},
                "bodyHtml": {"type": "string"},
                "label": {"type": "string"},
                "dealId": {"type": "string"},
            },
            "required": ["clientId", "subject", "bodyHtml", "label"],
        },
        category="draft",
        requires_client=True,
    ),
    ToolSpec(
        name="propose_social_post",
        description="Draft a social post for human approval. NEVER publishes automatically.",
        input_schema={
            "type": "object",
            "properties": {
                "clientId": {"type": "string"},
                "platform": {"type": "string"},
                "caption": {"type": "string"},
                "label": {"type": "string"},
            },
            "required": ["clientId", "caption", "label"],
        },
        category="draft",
        requires_client=True,
    ),
    ToolSpec(
        name="propose_task",
        description="Create a task draft for human approval. NEVER assigns automatically.",
        input_schema={
            "type": "object",
            "properties": {
                "clientId": {"type": "string"},
                "title": {"type": "string"},
                "description": {"type": "string"},
                "dueDate": {"type": "string"},
                "label": {"type": "string"},
            },
            "required": ["clientId", "title", "label"],
        },
        category="draft",
        requires_client=True,
    ),
    ToolSpec(
        name="propose_invoice",
        description="Draft an invoice for manager approval. NEVER sends or charges automatically.",
        input_schema={
            "type": "object",
            "properties": {
                "clientId": {"type": "string"},
                "contactName": {"type": "string"},
                "amountInr": {"type": "number"},
                "description": {"type": "string"},
                "label": {"type": "string"},
            },
            "required": ["clientId", "amountInr", "description", "label"],
        },
        category="draft",
        requires_client=True,
        min_role="manager",
    ),
    ToolSpec(
        name="propose_whatsapp_broadcast",
        description="Draft a WhatsApp broadcast for human approval. NEVER sends automatically.",
        input_schema={
            "type": "object",
            "properties": {
                "clientId": {"type": "string"},
                "message": {"type": "string"},
                "label": {"type": "string"},
            },
            "required": ["clientId", "message", "label"],
        },
        category="draft",
        requires_client=True,
    ),
    ToolSpec(
        name="propose_social_posts",
        description="Draft multiple social posts for human approval.",
        input_schema={
            "type": "object",
            "properties": {
                "clientId": {"type": "string"},
                "posts": {"type": "array", "items": {"type": "object"}},
                "label": {"type": "string"},
            },
            "required": ["clientId", "posts", "label"],
        },
        category="draft",
        requires_client=True,
    ),
    # ── Self-knowledge / introspection (read-only, real data) ──
    ToolSpec(
        name="get_my_capabilities",
        description=(
            "Return Novaro AI's real wired capabilities: tools, features, providers, content types, "
            "languages, and honest limitations. Use for 'what can you do?' questions."
        ),
        input_schema={"type": "object", "properties": {}, "required": []},
        category="read",
    ),
    ToolSpec(
        name="get_brain_status",
        description=(
            "Return Novaro Brain stats: knowledge entry count, brain answer %, recent learned entries, "
            "topics covered, and low-confidence gaps. Use for 'what have you learned?' questions."
        ),
        input_schema={"type": "object", "properties": {}, "required": []},
        category="read",
    ),
    ToolSpec(
        name="get_memory_summary",
        description=(
            "Return persistent memory counts and recent entries (agency, user, client scopes). "
            "Optional clientId for client-scoped memories."
        ),
        input_schema={
            "type": "object",
            "properties": {"clientId": {"type": "string"}},
            "required": [],
        },
        category="read",
    ),
    ToolSpec(
        name="get_client_knowledge",
        description=(
            "Summarize what Novaro knows about a specific client: memories, Brain entries, brand profile. "
            "Use for 'what do you know about <client>?' questions."
        ),
        input_schema={
            "type": "object",
            "properties": {"clientId": {"type": "string"}},
            "required": ["clientId"],
        },
        category="read",
        requires_client=True,
    ),
    ToolSpec(
        name="get_training_guidance",
        description=(
            "Explain how to make Novaro smarter: feedback loop, document ingestion, Brain curation, memories. "
            "Use for 'how do I make you smarter?' questions."
        ),
        input_schema={"type": "object", "properties": {}, "required": []},
        category="read",
    ),
    ToolSpec(
        name="check_capability",
        description=(
            "Check whether a specific capability exists in the wired registry. "
            "Use before claiming Novaro can do something — returns honest yes/no."
        ),
        input_schema={
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
        category="read",
    ),
]

TOOL_BY_NAME = {s.name: s for s in TOOL_SPECS}


def get_tool_definitions_for_user(user: dict) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for spec in TOOL_SPECS:
        if not role_allows(user, spec.min_role):
            continue
        out.append(
            {
                "name": spec.name,
                "description": spec.description,
                "input_schema": spec.input_schema,
            }
        )
    return out
