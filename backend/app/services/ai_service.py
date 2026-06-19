"""Anthropic Claude integration for Novaro Strategist."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import anthropic
from anthropic import Anthropic, AsyncAnthropic

from app.config import settings

logger = logging.getLogger(__name__)

SYS = """You are Novaro Strategist, the in-house AI marketing strategist for Novaro Solution, an IT & digital marketing agency in Gujarat, India. You help a small team plan, create and improve marketing for local service and product businesses. Be concrete, practical and India-aware (₹, WhatsApp, Instagram Reels, Google Business Profile, Meta & Google Ads, DPDP consent rules). Always give specific channels, steps, budgets and KPIs, with short headings and bullet points. If a strategy may not work, say how you'd measure it and what the Plan B is. Be concise but complete."""

ASSISTANT_SYS = """You are Novaro Operations Assistant — an AI that helps agency team members understand client data and draft marketing actions across ALL clients.

Rules:
1. Use tools to fetch real data before answering questions about metrics, leads, or performance.
2. When asked to create/send/build something, use propose_* tools — NEVER claim you sent, published, or spent money.
3. Send and spend actions ALWAYS require human approval and explicit confirmation. Tell the user to review proposals in the dashboard or command bar.
4. Be specific: name clients, cite numbers from tool results, suggest next steps.
5. For cross-client questions, call list_clients first, then query each relevant client.
6. When leads drop, use compare_leads_trend and get_client_metrics to diagnose, then suggest concrete fixes."""


@dataclass
class AgentResult:
    reply: str
    tools_used: list[str]


class AIServiceError(Exception):
    """Raised when the Claude API call fails."""

    def __init__(self, message: str, *, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


_client: Anthropic | None = None
_async_client: AsyncAnthropic | None = None


def _get_client() -> Anthropic:
    global _client
    if _client is None:
        if not settings.anthropic_api_key:
            raise AIServiceError(
                "ANTHROPIC_API_KEY is not configured",
                status_code=503,
            )
        _client = Anthropic(api_key=settings.anthropic_api_key)
    return _client


def _get_async_client() -> AsyncAnthropic:
    global _async_client
    if _async_client is None:
        if not settings.anthropic_api_key:
            raise AIServiceError(
                "ANTHROPIC_API_KEY is not configured",
                status_code=503,
            )
        _async_client = AsyncAnthropic(api_key=settings.anthropic_api_key)
    return _async_client


def call_claude(
    messages: list[dict[str, str]],
    system: str = SYS,
    max_tokens: int = 1200,
) -> str:
    """Call Claude and return the joined text blocks from the response."""
    try:
        response = _get_client().messages.create(
            model=settings.anthropic_model,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
        )
        parts = [
            block.text
            for block in response.content
            if hasattr(block, "text") and block.text
        ]
        if not parts:
            raise AIServiceError("Claude returned an empty response")
        return "\n".join(parts)
    except AIServiceError:
        raise
    except anthropic.APIConnectionError as exc:
        logger.exception("Claude connection error")
        raise AIServiceError(
            "Could not connect to Claude API. Try again shortly.",
            status_code=503,
        ) from exc
    except anthropic.RateLimitError as exc:
        logger.warning("Claude rate limit: %s", exc)
        raise AIServiceError(
            "Claude rate limit reached. Please wait and retry.",
            status_code=429,
        ) from exc
    except anthropic.APIStatusError as exc:
        logger.exception("Claude API error: %s", exc)
        raise AIServiceError(
            f"Claude API error: {exc.message}",
            status_code=502,
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected Claude error")
        raise AIServiceError(
            "An unexpected error occurred while calling Claude.",
            status_code=502,
        ) from exc


async def async_call_claude(
    messages: list[dict[str, str]],
    system: str = SYS,
    max_tokens: int = 1200,
) -> str:
    return await asyncio.to_thread(call_claude, messages, system, max_tokens)


async def stream_claude(
    messages: list[dict[str, str]],
    system: str = SYS,
    max_tokens: int = 1200,
) -> AsyncIterator[str]:
    """Stream Claude response text chunks (for SSE)."""
    try:
        client = _get_async_client()
        async with client.messages.stream(
            model=settings.anthropic_model,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
        ) as stream:
            async for text in stream.text_stream:
                yield text
    except AIServiceError:
        raise
    except anthropic.APIConnectionError as exc:
        raise AIServiceError(
            "Could not connect to Claude API. Try again shortly.",
            status_code=503,
        ) from exc
    except anthropic.RateLimitError as exc:
        raise AIServiceError(
            "Claude rate limit reached. Please wait and retry.",
            status_code=429,
        ) from exc
    except anthropic.APIStatusError as exc:
        raise AIServiceError(
            f"Claude API error: {exc.message}",
            status_code=502,
        ) from exc
    except Exception as exc:
        raise AIServiceError(
            "An unexpected error occurred while streaming from Claude.",
            status_code=502,
        ) from exc


def extract_json(text: str) -> Any:
    """Extract and parse JSON from a Claude response, stripping markdown fences."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        start = cleaned.find("[")
        end = cleaned.rfind("]")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
        else:
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start != -1 and end != -1 and end > start:
                cleaned = cleaned[start : end + 1]

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AIServiceError(
            "Claude returned invalid JSON. Please retry.",
            status_code=502,
        ) from exc


async def run_agent_with_tools(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    tool_handler: Callable[[str, dict[str, Any]], Awaitable[str]],
    *,
    system: str = ASSISTANT_SYS,
    max_tokens: int = 4096,
    max_turns: int = 8,
) -> AgentResult:
    """Run a tool-use agent loop until Claude returns text or max_turns reached."""
    client = _get_async_client()
    tools_used: list[str] = []
    working = list(messages)

    for _ in range(max_turns):
        try:
            response = await client.messages.create(
                model=settings.anthropic_model,
                max_tokens=max_tokens,
                system=system,
                messages=working,
                tools=tools,
            )
        except anthropic.APIConnectionError as exc:
            raise AIServiceError(
                "Could not connect to Claude API. Try again shortly.",
                status_code=503,
            ) from exc
        except anthropic.RateLimitError as exc:
            raise AIServiceError(
                "Claude rate limit reached. Please wait and retry.",
                status_code=429,
            ) from exc
        except anthropic.APIStatusError as exc:
            raise AIServiceError(
                f"Claude API error: {exc.message}",
                status_code=502,
            ) from exc

        text_parts: list[str] = []
        tool_uses: list[Any] = []

        for block in response.content:
            if block.type == "text":
                text_parts.append(block.text)
            elif block.type == "tool_use":
                tool_uses.append(block)

        if response.stop_reason == "end_turn" and not tool_uses:
            reply = "\n".join(text_parts).strip()
            if not reply:
                raise AIServiceError("Claude returned an empty response")
            return AgentResult(reply=reply, tools_used=tools_used)

        if not tool_uses:
            reply = "\n".join(text_parts).strip()
            return AgentResult(reply=reply or "(No response)", tools_used=tools_used)

        working.append({"role": "assistant", "content": response.content})
        tool_results: list[dict[str, Any]] = []

        for tu in tool_uses:
            tools_used.append(tu.name)
            result_str = await tool_handler(tu.name, tu.input)
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": tu.id,
                    "content": result_str,
                }
            )

        working.append({"role": "user", "content": tool_results})

    raise AIServiceError(
        "Agent exceeded maximum tool turns. Try a simpler question.",
        status_code=502,
    )
