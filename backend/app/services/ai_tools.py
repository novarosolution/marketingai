"""Tool definitions and handlers for the Novaro operations assistant."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.ai_proposals import create_proposal
from app.services.context import (
    format_client_context,
    get_client_doc,
    summarize_client_metrics,
)
from app.utils.crud import parse_object_id


@dataclass
class ToolContext:
    db: AsyncIOMotorDatabase
    user: dict
    default_client_id: str | None = None
    proposal_ids: list[str] = field(default_factory=list)


def get_tool_definitions() -> list[dict[str, Any]]:
    """Anthropic tool schemas for the operations assistant."""
    return [
        {
            "name": "list_clients",
            "description": "List all clients the team manages with id, name, industry, status.",
            "input_schema": {"type": "object", "properties": {}, "required": []},
        },
        {
            "name": "get_client_metrics",
            "description": "Get marketing metrics summary for a client (spend, leads, ROAS, by source).",
            "input_schema": {
                "type": "object",
                "properties": {
                    "clientId": {"type": "string", "description": "Client MongoDB id"},
                    "days": {"type": "integer", "description": "Lookback days", "default": 30},
                },
                "required": ["clientId"],
            },
        },
        {
            "name": "get_client_context",
            "description": "Get client profile, brand notes, and contact info.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "clientId": {"type": "string"},
                },
                "required": ["clientId"],
            },
        },
        {
            "name": "compare_leads_trend",
            "description": "Compare leads this week vs prior week for a client to explain drops or gains.",
            "input_schema": {
                "type": "object",
                "properties": {"clientId": {"type": "string"}},
                "required": ["clientId"],
            },
        },
        {
            "name": "list_pending_approvals",
            "description": "List pending approval requests and AI proposals for a client.",
            "input_schema": {
                "type": "object",
                "properties": {"clientId": {"type": "string"}},
                "required": ["clientId"],
            },
        },
        {
            "name": "propose_whatsapp_broadcast",
            "description": (
                "Draft a WhatsApp broadcast for human approval. NEVER sends automatically."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "clientId": {"type": "string"},
                    "message": {"type": "string"},
                    "label": {"type": "string", "description": "Short label for the proposal"},
                },
                "required": ["clientId", "message", "label"],
            },
        },
        {
            "name": "propose_email_campaign",
            "description": "Draft an email campaign for human approval. NEVER sends automatically.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "clientId": {"type": "string"},
                    "name": {"type": "string"},
                    "subject": {"type": "string"},
                    "bodyHtml": {"type": "string"},
                    "label": {"type": "string"},
                },
                "required": ["clientId", "subject", "bodyHtml", "label"],
            },
        },
        {
            "name": "propose_social_posts",
            "description": "Draft social posts for human approval. NEVER publishes automatically.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "clientId": {"type": "string"},
                    "posts": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "platform": {"type": "string"},
                                "caption": {"type": "string"},
                                "scheduledAt": {"type": "string"},
                            },
                        },
                    },
                    "label": {"type": "string"},
                },
                "required": ["clientId", "posts", "label"],
            },
        },
        {
            "name": "propose_funnel",
            "description": "Draft a marketing funnel structure for human approval.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "clientId": {"type": "string"},
                    "name": {"type": "string"},
                    "steps": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "type": {"type": "string"},
                                "description": {"type": "string"},
                            },
                        },
                    },
                    "label": {"type": "string"},
                },
                "required": ["clientId", "name", "steps", "label"],
            },
        },
        {
            "name": "propose_strategy",
            "description": "Save a strategy plan as draft for human review.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "clientId": {"type": "string"},
                    "goal": {"type": "string"},
                    "planMarkdown": {"type": "string"},
                    "channels": {"type": "array", "items": {"type": "string"}},
                    "label": {"type": "string"},
                },
                "required": ["clientId", "planMarkdown", "label"],
            },
        },
    ]


async def execute_tool(
    name: str,
    tool_input: dict[str, Any],
    ctx: ToolContext,
) -> str:
    """Run a tool and return a JSON string for the model."""
    db = ctx.db

    if name == "list_clients":
        cursor = db.clients.find({}, {"name": 1, "industry": 1, "status": 1, "type": 1})
        clients = [
            {
                "id": str(c["_id"]),
                "name": c.get("name"),
                "industry": c.get("industry"),
                "status": c.get("status"),
                "type": c.get("type"),
            }
            async for c in cursor
        ]
        return json.dumps({"clients": clients})

    client_id = tool_input.get("clientId") or ctx.default_client_id
    if name != "list_clients" and not client_id:
        return json.dumps({"error": "clientId is required for this tool"})

    if name == "get_client_metrics":
        summary = await summarize_client_metrics(
            db, client_id, days=int(tool_input.get("days", 30))
        )
        return json.dumps({"clientId": client_id, "metrics": summary})

    if name == "get_client_context":
        client = await get_client_doc(db, client_id)
        return json.dumps(
            {"clientId": client_id, "context": format_client_context(client)}
        )

    if name == "compare_leads_trend":
        oid = parse_object_id(client_id, "clientId")
        from datetime import date, timedelta

        today = date.today()
        week_start = today - timedelta(days=7)
        prev_start = today - timedelta(days=14)

        async def _sum_leads(since: str, until: str) -> int:
            pipeline = [
                {
                    "$match": {
                        "clientId": oid,
                        "date": {"$gte": since, "$lt": until},
                    }
                },
                {"$group": {"_id": None, "leads": {"$sum": "$leads"}}},
            ]
            rows = await db.metrics.aggregate(pipeline).to_list(1)
            return int(rows[0]["leads"]) if rows else 0

        this_week = await _sum_leads(week_start.isoformat(), today.isoformat())
        prev_week = await _sum_leads(prev_start.isoformat(), week_start.isoformat())
        change_pct = (
            round((this_week - prev_week) / prev_week * 100, 1) if prev_week else None
        )
        return json.dumps(
            {
                "clientId": client_id,
                "thisWeekLeads": this_week,
                "priorWeekLeads": prev_week,
                "changePercent": change_pct,
            }
        )

    if name == "list_pending_approvals":
        oid = parse_object_id(client_id, "clientId")
        approvals = await db.approval_requests.find(
            {"clientId": oid, "status": "pending"}
        ).to_list(10)
        proposals = await db.ai_proposals.find(
            {"clientId": oid, "status": "pending"}
        ).to_list(10)
        return json.dumps(
            {
                "approvals": [
                    {
                        "id": str(a["_id"]),
                        "label": a.get("resourceLabel", a.get("resourceType")),
                    }
                    for a in approvals
                ],
                "proposals": [
                    {
                        "id": str(p["_id"]),
                        "label": p.get("action", {}).get("label"),
                        "risk": p.get("action", {}).get("risk"),
                    }
                    for p in proposals
                ],
            }
        )

    propose_handlers = {
        "propose_whatsapp_broadcast": (
            "save_whatsapp_broadcast_draft",
            lambda inp: {
                "message": inp["message"],
                "segmentId": inp.get("segmentId"),
            },
        ),
        "propose_email_campaign": (
            "save_email_draft",
            lambda inp: {
                "name": inp.get("name", "AI email"),
                "subject": inp["subject"],
                "bodyHtml": inp["bodyHtml"],
            },
        ),
        "propose_social_posts": (
            "save_social_posts_draft",
            lambda inp: {"posts": inp["posts"]},
        ),
        "propose_funnel": (
            "save_funnel_draft",
            lambda inp: {"name": inp["name"], "steps": inp["steps"]},
        ),
        "propose_strategy": (
            "save_strategy_draft",
            lambda inp: {
                "goal": inp.get("goal", ""),
                "planMarkdown": inp["planMarkdown"],
                "channels": inp.get("channels", []),
            },
        ),
    }

    if name in propose_handlers:
        kind, payload_fn = propose_handlers[name]
        doc = await create_proposal(
            db,
            client_id=client_id,
            kind=kind,
            label=tool_input["label"],
            payload=payload_fn(tool_input),
            user=ctx.user,
            source="assistant",
        )
        pid = str(doc["_id"])
        ctx.proposal_ids.append(pid)
        return json.dumps(
            {
                "proposalId": pid,
                "status": "pending",
                "message": (
                    "Proposal created for human approval. "
                    "It will NOT execute until approved and confirmed."
                ),
            }
        )

    return json.dumps({"error": f"Unknown tool: {name}"})
