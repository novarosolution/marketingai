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
from app.services.ai_persona import build_assistant_system, build_chat_system

logger = logging.getLogger(__name__)

SYS = build_chat_system("balanced")
ASSISTANT_SYS = build_assistant_system("balanced")


@dataclass
class AgentResult:
    reply: str
    tools_used: list[str]
    provider: str = "claude"


def agent_tools_available() -> bool:
    """True when Claude or Groq can run the tool-use agent loop."""
    return claude_invoke_available() or settings.groq_configured()


class AIServiceError(Exception):
    """Raised when the Claude API call fails."""

    def __init__(self, message: str, *, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


_client: Anthropic | None = None
_async_client: AsyncAnthropic | None = None
_claude_auth_invalid = False


def mark_claude_auth_invalid() -> None:
    global _claude_auth_invalid, _client, _async_client
    if not _claude_auth_invalid:
        _claude_auth_invalid = True
        _client = None
        _async_client = None
        logger.warning("Claude disabled for this process after invalid API key")


def claude_invoke_available() -> bool:
    return bool(settings.anthropic_api_key) and not _claude_auth_invalid


def _claude_api_error(exc: anthropic.APIStatusError) -> AIServiceError:
    if exc.status_code == 401:
        mark_claude_auth_invalid()
        return AIServiceError(
            "Claude API key invalid — generate a new key at console.anthropic.com",
            status_code=401,
        )
    return AIServiceError(f"Claude API error: {exc.message}", status_code=502)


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
    except anthropic.AuthenticationError as exc:
        mark_claude_auth_invalid()
        raise AIServiceError(
            "Claude API key invalid — generate a new key at console.anthropic.com",
            status_code=401,
        ) from exc
    except anthropic.APIStatusError as exc:
        logger.exception("Claude API error: %s", exc)
        raise _claude_api_error(exc) from exc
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
    except anthropic.AuthenticationError as exc:
        mark_claude_auth_invalid()
        raise AIServiceError(
            "Claude API key invalid — generate a new key at console.anthropic.com",
            status_code=401,
        ) from exc
    except anthropic.APIStatusError as exc:
        raise _claude_api_error(exc) from exc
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
    """Run a tool-use agent loop; Claude first, Groq fallback when Claude unavailable."""
    if claude_invoke_available():
        try:
            return await _run_claude_agent_with_tools(
                messages,
                tools,
                tool_handler,
                system=system,
                max_tokens=max_tokens,
                max_turns=max_turns,
            )
        except AIServiceError as exc:
            if exc.status_code not in (401, 403, 503) or not settings.groq_configured():
                raise
            logger.info("Claude agent failed (%s) — falling back to Groq tools", exc.status_code)
    if settings.groq_configured():
        return await _run_groq_agent_with_tools(
            messages,
            tools,
            tool_handler,
            system=system,
            max_tokens=max_tokens,
            max_turns=max_turns,
        )
    raise AIServiceError(
        "No tool-capable AI provider configured (Claude or Groq required).",
        status_code=503,
    )


async def _run_claude_agent_with_tools(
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
        except anthropic.AuthenticationError as exc:
            mark_claude_auth_invalid()
            raise AIServiceError(
                "Claude API key invalid — generate a new key at console.anthropic.com",
                status_code=401,
            ) from exc
        except anthropic.APIStatusError as exc:
            raise _claude_api_error(exc) from exc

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
            return AgentResult(reply=reply, tools_used=tools_used, provider="claude")

        if not tool_uses:
            reply = "\n".join(text_parts).strip()
            return AgentResult(reply=reply or "(No response)", tools_used=tools_used, provider="claude")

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


async def _run_groq_agent_with_tools(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    tool_handler: Callable[[str, dict[str, Any]], Awaitable[str]],
    *,
    system: str = ASSISTANT_SYS,
    max_tokens: int = 4096,
    max_turns: int = 8,
) -> AgentResult:
    """Groq OpenAI-compatible tool-use loop (free-tier fallback)."""
    import httpx

    groq_tools = [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["input_schema"],
            },
        }
        for t in tools
    ]
    oai_messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for msg in messages:
        if msg.get("role") in ("user", "assistant") and msg.get("content"):
            oai_messages.append({"role": msg["role"], "content": msg["content"]})

    tools_used: list[str] = []

    for _ in range(max_turns):
        async with httpx.AsyncClient(timeout=120) as client:
            res = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.groq_model,
                    "messages": oai_messages,
                    "tools": groq_tools,
                    "tool_choice": "auto",
                    "max_tokens": max_tokens,
                },
            )
            if res.status_code == 429:
                raise AIServiceError("Groq rate limited", status_code=429)
            if res.status_code >= 400:
                raise AIServiceError(
                    f"Groq tool agent error {res.status_code}: {res.text[:200]}",
                    status_code=502,
                )
            data = res.json()

        choice = data["choices"][0]
        msg = choice["message"]
        tool_calls = msg.get("tool_calls") or []

        if not tool_calls:
            reply = (msg.get("content") or "").strip()
            if not reply:
                raise AIServiceError("Groq returned an empty response")
            return AgentResult(reply=reply, tools_used=tools_used, provider="groq")

        oai_messages.append(msg)
        for tc in tool_calls:
            fn = tc["function"]
            name = fn["name"]
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            tools_used.append(name)
            result_str = await tool_handler(name, args)
            oai_messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result_str,
                }
            )

    raise AIServiceError(
        "Agent exceeded maximum tool turns. Try a simpler question.",
        status_code=502,
    )
