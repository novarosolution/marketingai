"""Tool handlers for the Novaro operations assistant."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.ai_proposals import create_proposal
from app.services.ai_tool_registry import get_tool_definitions_for_user
from app.services.analytics import get_overview
from app.services.brand_context import format_brand_context, get_brand_kit
from app.services.client_access import client_ids_for_user
from app.services.context import get_client_context, summarize_client_metrics
from app.utils.crud import parse_object_id


def _as_date(val: Any) -> date | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    if isinstance(val, str):
        try:
            return datetime.fromisoformat(val.replace("Z", "+00:00")).date()
        except ValueError:
            return None
    return None


@dataclass
class ToolContext:
    db: AsyncIOMotorDatabase
    user: dict
    default_client_id: str | None = None
    proposal_ids: list[str] = field(default_factory=list)


def get_tool_definitions(user: dict | None = None) -> list[dict[str, Any]]:
    if user:
        return get_tool_definitions_for_user(user)
    from app.services.ai_tool_registry import TOOL_SPECS

    return [
        {"name": s.name, "description": s.description, "input_schema": s.input_schema}
        for s in TOOL_SPECS
    ]


async def execute_tool(
    name: str,
    tool_input: dict[str, Any],
    ctx: ToolContext,
) -> str:
    from app.services.ai_tool_runner import invoke_tool

    return await invoke_tool(name, tool_input, ctx)


async def execute_tool_impl(
    name: str,
    tool_input: dict[str, Any],
    ctx: ToolContext,
) -> str:
    db = ctx.db

    if name == "list_clients":
        allowed = await client_ids_for_user(db, ctx.user)
        cursor = db.clients.find(
            {"_id": {"$in": allowed}},
            {"name": 1, "industry": 1, "status": 1, "type": 1},
        )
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
    _NO_CLIENT_TOOLS = (
        "list_clients",
        "search_brain",
        "search_web",
        "get_my_capabilities",
        "get_brain_status",
        "get_memory_summary",
        "get_training_guidance",
        "check_capability",
    )
    if name not in _NO_CLIENT_TOOLS and not client_id:
        return json.dumps({"error": "clientId is required for this tool"})

    if name == "list_crm_contacts":
        oid = parse_object_id(client_id, "clientId")
        limit = int(tool_input.get("limit", 20))
        docs = await db.contacts.find({"clientId": oid}).limit(limit).to_list(limit)
        return json.dumps(
            {
                "contacts": [
                    {
                        "id": str(c["_id"]),
                        "name": c.get("name"),
                        "email": c.get("email"),
                        "phone": c.get("phone"),
                        "stage": c.get("lifecycleStage"),
                        "tags": c.get("tags", [])[:5],
                    }
                    for c in docs
                ]
            }
        )

    if name == "list_crm_deals":
        oid = parse_object_id(client_id, "clientId")
        limit = int(tool_input.get("limit", 20))
        docs = await db.deals.find({"clientId": oid, "status": "open"}).sort(
            "expectedClose", 1
        ).limit(limit).to_list(limit)
        return json.dumps(
            {
                "deals": [
                    {
                        "id": str(d["_id"]),
                        "title": d.get("title"),
                        "valueInr": d.get("value", 0),
                        "stage": d.get("stage"),
                        "probability": d.get("probability"),
                        "expectedClose": str(d.get("expectedClose") or ""),
                        "contactId": str(d.get("contactId") or ""),
                    }
                    for d in docs
                ]
            }
        )

    if name == "get_deals_at_risk":
        oid = parse_object_id(client_id, "clientId")
        limit = int(tool_input.get("limit", 5))
        docs = await db.deals.find({"clientId": oid, "status": "open"}).sort(
            "expectedClose", 1
        ).limit(40).to_list(40)
        today = date.today()
        scored: list[dict[str, Any]] = []
        for d in docs:
            risk_score = 0
            reasons: list[str] = []
            prob = int(d.get("probability") or 0)
            if prob < 45:
                risk_score += 2
                reasons.append("low win probability")
            exp = _as_date(d.get("expectedClose"))
            if exp:
                if exp < today:
                    risk_score += 4
                    reasons.append("past expected close date")
                elif (exp - today).days <= 7 and prob < 60:
                    risk_score += 2
                    reasons.append("closing soon with weak probability")
            value = float(d.get("value") or 0)
            if value >= 50000 and d.get("stage") in ("lead", "qualified", "proposal"):
                risk_score += 2
                reasons.append("high value stuck early in pipeline")
            if risk_score > 0:
                scored.append(
                    {
                        "dealId": str(d["_id"]),
                        "title": d.get("title"),
                        "valueInr": value,
                        "stage": d.get("stage"),
                        "probability": prob,
                        "expectedClose": str(exp or ""),
                        "riskScore": risk_score,
                        "reasons": reasons,
                        "contactId": str(d.get("contactId") or ""),
                    }
                )
        scored.sort(key=lambda x: x["riskScore"], reverse=True)
        return json.dumps({"clientId": client_id, "atRiskDeals": scored[:limit]})

    if name == "get_client_metrics":
        summary = await summarize_client_metrics(
            db, client_id, days=int(tool_input.get("days", 30))
        )
        return json.dumps({"clientId": client_id, "metrics": summary})

    if name == "get_analytics_overview":
        range_key = tool_input.get("range", "30d")
        if range_key not in ("7d", "30d", "90d", "6m"):
            range_key = "30d"
        overview = await get_overview(db, client_id, range_key)  # type: ignore[arg-type]
        return json.dumps({"clientId": client_id, "overview": overview})

    if name == "get_ad_metrics":
        oid = parse_object_id(client_id, "clientId")
        days = int(tool_input.get("days", 30))
        since = (date.today() - timedelta(days=days)).isoformat()
        rows = await db.metrics.find(
            {
                "clientId": oid,
                "date": {"$gte": since},
                "$or": [
                    {"source": {"$regex": "meta", "$options": "i"}},
                    {"source": {"$regex": "google", "$options": "i"}},
                    {"source": {"$regex": "ads", "$options": "i"}},
                ],
            }
        ).to_list(500)
        spend = sum(float(r.get("spend") or 0) for r in rows)
        leads = sum(int(r.get("leads") or 0) for r in rows)
        revenue = sum(float(r.get("revenue") or 0) for r in rows)
        insights = await db.insights.find(
            {"clientId": oid, "type": {"$in": ["ads", "optimize", "warn"]}}
        ).sort("createdAt", -1).limit(5).to_list(5)
        return json.dumps(
            {
                "clientId": client_id,
                "days": days,
                "spendInr": round(spend, 2),
                "leads": leads,
                "revenueInr": round(revenue, 2),
                "roas": round(revenue / spend, 2) if spend else 0,
                "recentInsights": [
                    {"title": i.get("title"), "body": (i.get("body") or "")[:200]}
                    for i in insights
                ],
            }
        )

    if name == "get_seo_snapshot":
        oid = parse_object_id(client_id, "clientId")
        keywords = await db.seo_keywords.find({"clientId": oid}).to_list(50)
        ranks = [k.get("currentRank") for k in keywords if k.get("currentRank")]
        avg_rank = round(sum(ranks) / len(ranks), 1) if ranks else None
        audit = await db.seo_audits.find_one({"clientId": oid}, sort=[("createdAt", -1)])
        return json.dumps(
            {
                "clientId": client_id,
                "keywordCount": len(keywords),
                "avgRank": avg_rank,
                "topKeywords": [
                    {"keyword": k.get("keyword"), "rank": k.get("currentRank")}
                    for k in keywords[:8]
                ],
                "lastAuditScore": audit.get("score") if audit else None,
            }
        )

    if name == "get_brand_profile":
        kit = await get_brand_kit(db, client_id)
        profile = await get_client_context(db, client_id)
        safe_kit: dict[str, Any] = {}
        if kit:
            safe_kit = {
                "voice": kit.get("voice"),
                "colors": kit.get("colors", [])[:6],
                "fonts": kit.get("fonts", [])[:4],
            }
        return json.dumps(
            {
                "clientId": client_id,
                "brandKit": safe_kit,
                "brandContextText": format_brand_context(kit),
                "profile": profile,
            }
        )

    if name == "search_brain":
        from app.services.brain.search import search_brain

        query = tool_input.get("query", "")
        matches = await search_brain(
            db,
            team_id=ctx.user["teamId"],
            query=query,
            client_id=tool_input.get("clientId") or client_id,
            limit=6,
            min_score=0.35,
        )
        return json.dumps(
            {
                "query": query,
                "results": [
                    {
                        "question": m.question[:200],
                        "answer": m.answer[:500],
                        "score": round(m.score, 3),
                        "kind": m.kind,
                    }
                    for m in matches
                ],
            }
        )

    if name == "search_web":
        from app.services.brain.web_research_engine import run_cited_web_answer

        query = tool_input.get("query", "")
        cited = await run_cited_web_answer(
            db,
            team_id=ctx.user["teamId"],
            user_id=ctx.user["_id"],
            query=query,
            client_id=ctx.default_client_id,
        )
        return json.dumps(
            {
                "query": query,
                "summary": cited.answer_markdown[:2000],
                "sources": cited.sources[:12],
                "fromCache": cited.from_cache,
                "queriesRun": cited.queries_run,
            }
        )

    if name == "compare_leads_trend":
        oid = parse_object_id(client_id, "clientId")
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
                "dealId": inp.get("dealId"),
            },
        ),
        "propose_social_posts": (
            "save_social_posts_draft",
            lambda inp: {"posts": inp["posts"]},
        ),
        "propose_social_post": (
            "save_social_posts_draft",
            lambda inp: {
                "posts": [
                    {
                        "platform": inp.get("platform", "ig"),
                        "caption": inp["caption"],
                    }
                ]
            },
        ),
        "propose_task": (
            "save_task_draft",
            lambda inp: {
                "title": inp["title"],
                "description": inp.get("description", ""),
                "dueDate": inp.get("dueDate"),
            },
        ),
        "propose_invoice": (
            "save_invoice_draft",
            lambda inp: {
                "contactName": inp.get("contactName", ""),
                "amountInr": inp["amountInr"],
                "description": inp["description"],
            },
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
                "kind": kind,
                "message": (
                    "Draft created for human approval. "
                    "It will NOT execute until approved and confirmed."
                ),
            }
        )

    if name == "get_my_capabilities":
        from app.services.self_knowledge.registry import build_capabilities_registry

        return json.dumps(build_capabilities_registry(ctx.user))

    if name == "get_brain_status":
        from app.services.self_knowledge.introspection import get_brain_self_stats

        data = await get_brain_self_stats(db, ctx.user["teamId"])
        return json.dumps(data, default=str)

    if name == "get_memory_summary":
        from app.services.self_knowledge.introspection import get_memory_self_summary

        data = await get_memory_self_summary(
            db,
            team_id=ctx.user["teamId"],
            user_id=ctx.user["_id"],
            client_id=tool_input.get("clientId") or ctx.default_client_id,
        )
        return json.dumps(data, default=str)

    if name == "get_client_knowledge":
        cid = tool_input.get("clientId") or ctx.default_client_id
        if not cid:
            return json.dumps({"error": "clientId is required"})
        from app.services.self_knowledge.introspection import get_client_knowledge_summary

        data = await get_client_knowledge_summary(
            db,
            team_id=ctx.user["teamId"],
            user_id=ctx.user["_id"],
            client_id=cid,
        )
        return json.dumps(data, default=str)

    if name == "get_training_guidance":
        from app.services.self_knowledge.introspection import get_training_loop_info

        return json.dumps(get_training_loop_info())

    if name == "check_capability":
        from app.services.self_knowledge.registry import has_capability

        return json.dumps(has_capability(tool_input.get("query", ""), ctx.user))

    return json.dumps({"error": f"Unknown tool: {name}"})
