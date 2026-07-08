"""Honest self-knowledge answers from real registry, Brain, and memory data."""

from __future__ import annotations

from typing import Any, Literal

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import settings

from app.services.client_access import client_ids_for_user
from app.services.self_knowledge.introspection import (
    get_brain_self_stats,
    get_client_knowledge_summary,
    get_memory_self_summary,
    get_training_loop_info,
)
from app.services.self_knowledge.registry import build_capabilities_registry, has_capability
from app.utils.crud import parse_object_id

SelfQueryKind = Literal[
    "capabilities",
    "learned",
    "client_knowledge",
    "strengths_weaknesses",
    "training",
    "memory",
    "capability_check",
    "general",
]

META_TRIGGERS: tuple[tuple[str, SelfQueryKind], ...] = (
    ("what can you do", "capabilities"),
    ("what are your capabilities", "capabilities"),
    ("what tools do you have", "capabilities"),
    ("what features", "capabilities"),
    ("what have you learned", "learned"),
    ("what's new in your knowledge", "learned"),
    ("whats new in your knowledge", "learned"),
    ("recently learned", "learned"),
    ("what do you know about me", "memory"),
    ("what do you remember", "memory"),
    ("what do you know about", "client_knowledge"),
    ("what do you know on", "client_knowledge"),
    ("tell me about", "client_knowledge"),
    ("what are you good at", "strengths_weaknesses"),
    ("what are you unsure", "strengths_weaknesses"),
    ("low confidence", "strengths_weaknesses"),
    ("how do i make you smarter", "training"),
    ("how can i make you smarter", "training"),
    ("how do you learn", "training"),
    ("training loop", "training"),
    ("can you make phone calls", "capability_check"),
    ("can you auto send", "capability_check"),
    ("can you post without approval", "capability_check"),
    ("are you a foundation model", "capability_check"),
    ("are you claude", "capability_check"),
    ("are you gpt", "capability_check"),
)


def is_self_knowledge_query(message: str) -> bool:
    lower = message.lower().strip()
    if lower.startswith(("what can you", "what do you know", "what have you", "how do i make you", "how can i make you")):
        return True
    return any(phrase in lower for phrase, _ in META_TRIGGERS)


def classify_self_query(message: str) -> SelfQueryKind:
    lower = message.lower().strip()
    for phrase, kind in META_TRIGGERS:
        if phrase in lower:
            return kind
    if "what do you know" in lower or "tell me about" in lower:
        return "client_knowledge"
    if "what can you" in lower or "capabilities" in lower:
        return "capabilities"
    if "learned" in lower or "knowledge" in lower:
        return "learned"
    return "general"


async def _resolve_client_from_message(
    db: AsyncIOMotorDatabase,
    user: dict,
    message: str,
    default_client_id: str | None,
) -> str | None:
    if default_client_id:
        return default_client_id
    allowed = await client_ids_for_user(db, user)
    lower = message.lower()
    for cid in allowed:
        doc = await db.clients.find_one({"_id": cid}, projection={"name": 1})
        if not doc:
            continue
        name = (doc.get("name") or "").lower()
        if name and name in lower:
            return str(cid)
    return None


def _format_capabilities(data: dict[str, Any]) -> str:
    identity = data["identity"]
    lines = [
        f"**{identity['name']}** — {identity['description']}",
        "",
        f"**Tools wired for you:** {data['toolCounts']['total']} total "
        f"({data['toolCounts']['read']} read, {data['toolCounts']['draft']} draft/approval-gated)",
        "",
        "**Read tools:** " + ", ".join(data["readTools"]),
        "",
        "**Draft tools (approval-gated):** " + ", ".join(data["draftTools"]),
        "",
        f"**AI features:** {data['featureCount']} registered (email, social, chat, SEO, CRM, Studio, etc.)",
        f"**Live providers:** {data['liveProviderCount']} configured in this environment",
        "",
        "**Content types:** " + "; ".join(data["contentTypes"]),
        "**Languages:** " + "; ".join(data["languages"]),
        "",
        "**Honest limitations:**",
    ]
    lines.extend(f"- {lim}" for lim in data["limitations"])
    return "\n".join(lines)


def _format_learned(brain: dict[str, Any]) -> str:
    lines = [
        "**What I've learned (Novaro Brain — real counts):**",
        "",
        f"- **{brain['knowledgeEntries']}** knowledge entries stored",
        f"- **{brain['brainPct']}%** of interactions answered from Brain (threshold {settings.brain_confidence_threshold})",
        f"- **{brain['feedbackCount']}** feedback events recorded",
        f"- **{brain['avgAcceptanceRate']}%** average acceptance rate across features",
        "",
    ]
    if brain.get("topicsCovered"):
        lines.append("**Topics covered:**")
        for t in brain["topicsCovered"][:8]:
            lines.append(f"- {t.get('taskType', 'generic')}: {t.get('count', 0)} entries")
        lines.append("")
    if brain.get("recentLearned"):
        lines.append(f"**Recent entries (last 7 days, {brain['recentLearnedCount']} shown):**")
        for e in brain["recentLearned"][:5]:
            lines.append(f"- [{e.get('kind')}] {e.get('question', '')[:80]}")
        lines.append("")
    if brain.get("lowConfidenceGaps"):
        lines.append("**Areas that often escalate to external AI (gaps):**")
        for g in brain["lowConfidenceGaps"][:5]:
            lines.append(f"- {g.get('feature')}: {g.get('escalations', 0)} escalations (30d)")
    return "\n".join(lines)


def _format_client_knowledge(data: dict[str, Any]) -> str:
    if data.get("error"):
        return f"I don't have access or data for that client: **{data['error']}**"
    lines = [
        f"**What I know about {data['clientName']}** (clientId `{data['clientId']}`):",
        "",
        f"- Industry: {data.get('industry') or 'not set'} · Status: {data.get('status')}",
        f"- **{data['brainKnowledgeEntries']}** Brain knowledge entries",
        f"- Brand profile: {data.get('brandProfile')}",
        "",
    ]
    if data.get("memoryItems"):
        lines.append("**Recent memories:**")
        for m in data["memoryItems"][:5]:
            lines.append(f"- [{m.get('scope')}] {m.get('content', '')[:120]}")
        lines.append("")
    if data.get("brainRecent"):
        lines.append("**Recent Brain entries:**")
        for b in data["brainRecent"][:4]:
            lines.append(f"- [{b.get('kind')}] {b.get('question', '')[:80]}")
    if not data.get("memoryItems") and not data.get("brainRecent"):
        lines.append("_No client-specific memories or Brain entries yet — ingest docs or chat to build knowledge._")
    return "\n".join(lines)


def _format_strengths(brain: dict[str, Any]) -> str:
    lines = ["**Where I'm confident vs unsure (from real acceptance rates):**", ""]
    if brain.get("strongAreas"):
        lines.append("**Strong (high acceptance):**")
        for s in brain["strongAreas"]:
            pct = round(s["acceptanceRate"] * 100)
            lines.append(f"- {s['feature']}: {pct}% acceptance")
        lines.append("")
    if brain.get("weakAreas"):
        lines.append("**Needs improvement (low acceptance):**")
        for w in brain["weakAreas"]:
            pct = round(w["acceptanceRate"] * 100)
            lines.append(f"- {w['feature']}: {pct}% acceptance")
        lines.append("")
    if brain.get("lowConfidenceGaps"):
        lines.append("**Brain gaps (escalated to external AI recently):**")
        for g in brain["lowConfidenceGaps"][:5]:
            lines.append(f"- {g.get('feature')}")
    if not brain.get("strongAreas") and not brain.get("weakAreas"):
        lines.append("_Not enough feedback data yet — accept/edit/reject outputs to build acceptance rates._")
    return "\n".join(lines)


def _format_training(info: dict[str, Any]) -> str:
    lines = [f"**{info['summary']}**", ""]
    for step in info["steps"]:
        lines.append(f"- **{step['action']}:** {step['detail']}")
    lines.append("")
    lines.append("**What I cannot do:**")
    lines.extend(f"- {d}" for d in info["doesNotDo"])
    return "\n".join(lines)


def _format_memory(mem: dict[str, Any]) -> str:
    lines = [
        "**What I remember (ai_memories — real counts):**",
        "",
        f"- Agency-wide: **{mem['agencyMemories']}** memories",
        f"- About you: **{mem['userMemories']}** memories",
        f"- Total active (incl. clients): **{mem['totalActive']}**",
        "",
    ]
    if mem.get("clientMemoryCounts"):
        lines.append("**Per client:**")
        for c in mem["clientMemoryCounts"][:8]:
            lines.append(f"- {c['clientName']}: {c['count']}")
        lines.append("")
    if mem.get("recentMemories"):
        lines.append("**Recent memories:**")
        for m in mem["recentMemories"][:5]:
            lines.append(f"- [{m.get('scope')}] {m.get('content', '')[:120]}")
    return "\n".join(lines)


async def build_self_knowledge_answer(
    db: AsyncIOMotorDatabase,
    *,
    user: dict,
    message: str,
    client_id: str | None = None,
) -> dict[str, Any]:
    """
    Build an honest answer from real registry/Brain/memory data.
    Returns { reply, queryKind, toolsUsed, sources }.
    """
    kind = classify_self_query(message)
    team_id = user["teamId"]
    user_id = user["_id"]
    tools_used: list[str] = []
    sources: dict[str, Any] = {}

    if kind == "capabilities" or kind == "general":
        reg = build_capabilities_registry(user)
        tools_used.append("get_my_capabilities")
        sources["registry"] = {"toolCount": reg["toolCounts"]["total"], "featureCount": reg["featureCount"]}
        reply = _format_capabilities(reg)

    elif kind == "learned":
        brain = await get_brain_self_stats(db, team_id)
        tools_used.append("get_brain_status")
        sources["brain"] = {
            "knowledgeEntries": brain["knowledgeEntries"],
            "brainPct": brain["brainPct"],
            "recentCount": brain["recentLearnedCount"],
        }
        reply = _format_learned(brain)

    elif kind == "client_knowledge":
        resolved = await _resolve_client_from_message(db, user, message, client_id)
        if not resolved:
            allowed = await client_ids_for_user(db, user)
            names = []
            for cid in allowed[:10]:
                doc = await db.clients.find_one({"_id": cid}, projection={"name": 1})
                if doc:
                    names.append(doc.get("name", str(cid)))
            reply = (
                "Which client? I can summarize Brain entries and memories for a specific client. "
                f"Your scoped clients include: {', '.join(names) or 'none'}."
            )
            tools_used.append("get_client_knowledge")
        else:
            data = await get_client_knowledge_summary(
                db, team_id=team_id, user_id=user_id, client_id=resolved
            )
            tools_used.append("get_client_knowledge")
            sources["client"] = {"clientId": resolved, "brainEntries": data.get("brainKnowledgeEntries", 0)}
            reply = _format_client_knowledge(data)

    elif kind == "strengths_weaknesses":
        brain = await get_brain_self_stats(db, team_id)
        tools_used.append("get_brain_status")
        sources["brain"] = {"strong": len(brain.get("strongAreas", [])), "weak": len(brain.get("weakAreas", []))}
        reply = _format_strengths(brain)

    elif kind == "training":
        info = get_training_loop_info()
        tools_used.append("get_training_guidance")
        sources["training"] = info
        reply = _format_training(info)

    elif kind == "memory":
        mem = await get_memory_self_summary(db, team_id=team_id, user_id=user_id, client_id=client_id)
        tools_used.append("get_memory_summary")
        sources["memory"] = {"totalActive": mem["totalActive"]}
        reply = _format_memory(mem)

    elif kind == "capability_check":
        check = has_capability(message, user)
        tools_used.append("check_capability")
        sources["check"] = check
        if check["hasCapability"]:
            reply = (
                f"Yes — that capability exists in my wired registry: "
                f"tools={check['matchedTools']}, features={check['matchedFeatures']}."
            )
        else:
            reply = f"No — {check['reason']} I only claim capabilities listed in my registry."

    else:
        reg = build_capabilities_registry(user)
        tools_used.append("get_my_capabilities")
        reply = _format_capabilities(reg)

    reply = (
        reply
        + "\n\n---\n"
        + "_Source: live registry, Brain, and memory — not invented. "
        + "I'm Novaro AI (knowledge + memory layer over an AI cascade), not a standalone foundation model._"
    )

    return {
        "reply": reply,
        "queryKind": kind,
        "toolsUsed": tools_used,
        "sources": sources,
    }
