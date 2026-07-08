"""Invoke AI tools with RBAC, client scoping, validation, and audit logging."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.ai_tool_registry import TOOL_BY_NAME, role_allows
from app.services.ai_tools import ToolContext, execute_tool_impl
from app.services.audit import log_audit
from app.services.client_access import assert_client_in_team
from app.utils.crud import parse_object_id

logger = logging.getLogger(__name__)


def _resolve_client_id(tool_input: dict[str, Any], ctx: ToolContext) -> str | None:
    """Use chat-scoped client when the model passes a missing or invalid clientId."""
    raw = tool_input.get("clientId") or ctx.default_client_id
    if not raw:
        return None
    try:
        parse_object_id(raw, "clientId")
        return str(raw)
    except HTTPException:
        if ctx.default_client_id:
            try:
                parse_object_id(ctx.default_client_id, "clientId")
                return str(ctx.default_client_id)
            except HTTPException:
                return None
        return None


async def invoke_tool(
    name: str,
    tool_input: dict[str, Any],
    ctx: ToolContext,
) -> str:
    """Run a permissioned tool; returns JSON string for the model."""
    spec = TOOL_BY_NAME.get(name)
    if not spec:
        return json.dumps({"error": f"Unknown tool: {name}"})

    if not role_allows(ctx.user, spec.min_role):
        await _audit_tool(ctx, name, tool_input, ok=False, error="forbidden_role")
        return json.dumps({"error": "You do not have permission to use this tool."})

    client_id = _resolve_client_id(tool_input, ctx)
    if spec.requires_client and not client_id:
        return json.dumps({"error": "clientId is required for this tool"})

    if client_id:
        tool_input = {**tool_input, "clientId": client_id}
        try:
            await assert_client_in_team(ctx.db, ctx.user, client_id)
        except HTTPException:
            await _audit_tool(ctx, name, tool_input, ok=False, error="client_access_denied")
            return json.dumps({"error": "Client not found or access denied."})

    try:
        result = await execute_tool_impl(name, tool_input, ctx)
        await _audit_tool(ctx, name, tool_input, ok=True)
        return result
    except HTTPException as exc:
        await _audit_tool(ctx, name, tool_input, ok=False, error=str(exc.detail))
        return json.dumps({"error": str(exc.detail)})
    except Exception as exc:
        logger.exception("Tool %s failed", name)
        await _audit_tool(ctx, name, tool_input, ok=False, error=str(exc)[:200])
        return json.dumps({"error": "Tool execution failed. Try again or narrow the request."})


async def _audit_tool(
    ctx: ToolContext,
    name: str,
    tool_input: dict[str, Any],
    *,
    ok: bool,
    error: str | None = None,
) -> None:
    client_id = _resolve_client_id(tool_input, ctx)
    await log_audit(
        ctx.db,
        user=ctx.user,
        action="execute",
        resource="ai_tool_call",
        resource_id=name,
        client_id=client_id,
        meta={
            "tool": name,
            "ok": ok,
            "error": error,
            "inputKeys": list(tool_input.keys())[:12],
        },
    )
