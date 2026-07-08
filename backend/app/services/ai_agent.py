"""Shared Novaro operations agent — tool-use for Strategist and ⌘K."""

from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.ai_assistant import ProposedActionSummary
from app.services.ai_service import ASSISTANT_SYS, AgentResult, run_agent_with_tools
from app.services.ai_tools import ToolContext, get_tool_definitions
from app.services.ai_tool_runner import invoke_tool
from app.utils.crud import parse_object_id

TOOL_TRIGGERS = (
    "show me",
    "list ",
    "top ",
    "draft",
    "deals",
    "deal ",
    "contacts",
    "contact ",
    "analytics",
    "metrics",
    "seo ",
    "search",
    "brand",
    "invoice",
    "task",
    "at risk",
    "re-engage",
    "reengage",
    "email for",
    "pull ",
    "look up",
    "brain",
    "web ",
    "what can you",
    "what do you know",
    "what have you learned",
    "what have you",
    "how do i make you smarter",
    "how can i make you smarter",
    "what are you good at",
    "what are your capabilities",
    "can you make phone",
    "can you auto send",
)


def needs_self_knowledge(message: str) -> bool:
    from app.services.self_knowledge.answers import is_self_knowledge_query

    return is_self_knowledge_query(message)


def needs_agent_tools(message: str) -> bool:
    lower = message.lower()
    if needs_self_knowledge(message):
        return True
    return any(t in lower for t in TOOL_TRIGGERS)


async def run_operations_agent(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    messages: list[dict[str, Any]],
    default_client_id: str | None = None,
    system: str = ASSISTANT_SYS,
) -> tuple[AgentResult, ToolContext]:
    ctx = ToolContext(db=db, user=user, default_client_id=default_client_id)

    async def handler(name: str, tool_input: dict) -> str:
        return await invoke_tool(name, tool_input, ctx)

    agent_system = system
    if default_client_id:
        agent_system = (
            f"{system}\n\nThe user selected clientId `{default_client_id}` — "
            "pass this exact value to every tool that accepts clientId."
        )

    result = await run_agent_with_tools(
        messages,
        get_tool_definitions(user),
        handler,
        system=agent_system,
        max_tokens=4096,
    )
    return result, ctx


async def proposals_from_context(
    db: AsyncIOMotorDatabase,
    ctx: ToolContext,
) -> list[ProposedActionSummary]:
    proposed: list[ProposedActionSummary] = []
    for pid in ctx.proposal_ids:
        doc = await db.ai_proposals.find_one({"_id": parse_object_id(pid, "_id")})
        if doc:
            action = doc.get("action", {})
            proposed.append(
                ProposedActionSummary(
                    _id=pid,
                    kind=action.get("kind", ""),
                    label=action.get("label", ""),
                    risk=action.get("risk", "draft"),
                    status="pending",
                )
            )
    return proposed
