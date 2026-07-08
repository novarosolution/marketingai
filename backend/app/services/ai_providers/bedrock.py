"""AWS Bedrock text provider (Nova / Llama — uses AWS free-tier credits)."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from app.config import settings
from app.services.ai_providers.base import TextGenerateResult, TextProvider
from app.services.ai_service import AIServiceError

logger = logging.getLogger(__name__)

# Set when IAM/model access blocks InvokeModel — skip Bedrock for rest of process.
_bedrock_access_denied = False


def mark_bedrock_access_denied() -> None:
    global _bedrock_access_denied
    if not _bedrock_access_denied:
        _bedrock_access_denied = True
        logger.warning("Bedrock disabled for this process after access denied")


def bedrock_invoke_available() -> bool:
    return settings.bedrock_configured() and not _bedrock_access_denied


def _bedrock_client():
    import boto3

    kwargs: dict[str, Any] = {"region_name": settings.bedrock_region}
    if settings.aws_access_key_id and settings.aws_secret_access_key:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    return boto3.client("bedrock-runtime", **kwargs)


def _messages_for_converse(
    messages: list[dict[str, str]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]] | None]:
    """Split Claude-style messages into Bedrock converse messages + system blocks."""
    system_blocks: list[dict[str, Any]] = []
    converse: list[dict[str, Any]] = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role == "system":
            system_blocks.append({"text": content})
            continue
        bedrock_role = "assistant" if role == "assistant" else "user"
        converse.append({"role": bedrock_role, "content": [{"text": content}]})
    return converse, system_blocks or None


class BedrockProvider(TextProvider):
    name = "bedrock"
    tier = "free"

    def is_available(self) -> bool:
        return bedrock_invoke_available()

    async def generate_text(
        self,
        prompt: str,
        *,
        system: str = "",
        max_tokens: int = 1200,
    ) -> TextGenerateResult:
        if not self.is_available():
            raise AIServiceError("AWS Bedrock not configured", status_code=503)
        messages = [{"role": "user", "content": [{"text": prompt}]}]
        system_blocks = [{"text": system}] if system else None
        return await self._converse(messages, system_blocks, max_tokens=max_tokens)

    async def generate_from_messages(
        self,
        messages: list[dict[str, str]],
        *,
        system: str = "",
        max_tokens: int = 1200,
    ) -> TextGenerateResult:
        converse, system_blocks = _messages_for_converse(messages)
        if system and not system_blocks:
            system_blocks = [{"text": system}]
        elif system and system_blocks:
            system_blocks = [{"text": f"{system_blocks[0]['text']}\n\n{system}"}] + system_blocks[1:]
        return await self._converse(converse, system_blocks, max_tokens=max_tokens)

    async def stream_messages(
        self,
        messages: list[dict[str, str]],
        *,
        system: str = "",
        max_tokens: int = 1200,
    ) -> AsyncIterator[str]:
        converse, system_blocks = _messages_for_converse(messages)
        if system:
            system_blocks = (system_blocks or []) + [{"text": system}]

        def _run_stream() -> list[str]:
            client = _bedrock_client()
            kwargs: dict[str, Any] = {
                "modelId": settings.bedrock_model_id,
                "messages": converse,
                "inferenceConfig": {"maxTokens": max_tokens, "temperature": 0.4},
            }
            if system_blocks:
                kwargs["system"] = system_blocks
            chunks: list[str] = []
            response = client.converse_stream(**kwargs)
            for event in response.get("stream", []):
                delta = event.get("contentBlockDelta", {}).get("delta", {})
                text = delta.get("text")
                if text:
                    chunks.append(text)
            return chunks

        try:
            parts = await asyncio.to_thread(_run_stream)
        except Exception as exc:
            err = str(exc)
            if "AccessDeniedException" in err or "not authorized" in err.lower():
                mark_bedrock_access_denied()
                raise AIServiceError(
                    "Bedrock access denied — enable model access in AWS Bedrock console "
                    "and add bedrock:InvokeModel to your IAM user",
                    status_code=403,
                ) from exc
            logger.warning("Bedrock stream failed: %s", exc)
            raise AIServiceError(f"Bedrock error: {exc}", status_code=502) from exc
        for part in parts:
            yield part

    async def _converse(
        self,
        messages: list[dict[str, Any]],
        system_blocks: list[dict[str, Any]] | None,
        *,
        max_tokens: int,
    ) -> TextGenerateResult:
        def _run() -> dict[str, Any]:
            client = _bedrock_client()
            kwargs: dict[str, Any] = {
                "modelId": settings.bedrock_model_id,
                "messages": messages,
                "inferenceConfig": {"maxTokens": max_tokens, "temperature": 0.4},
            }
            if system_blocks:
                kwargs["system"] = system_blocks
            return client.converse(**kwargs)

        try:
            data = await asyncio.to_thread(_run)
        except Exception as exc:
            err = str(exc)
            if "ThrottlingException" in err or "429" in err:
                raise AIServiceError("Bedrock rate limited", status_code=429) from exc
            if "AccessDeniedException" in err or "not authorized" in err.lower():
                mark_bedrock_access_denied()
                raise AIServiceError(
                    "Bedrock access denied — enable model access in AWS Bedrock console "
                    "and add bedrock:InvokeModel to your IAM user",
                    status_code=403,
                ) from exc
            logger.warning("Bedrock converse failed: %s", exc)
            raise AIServiceError(f"Bedrock error: {exc}", status_code=502) from exc

        output = data.get("output", {}).get("message", {}).get("content", [])
        text = "".join(block.get("text", "") for block in output if "text" in block).strip()
        usage = data.get("usage") or {}
        return TextGenerateResult(
            text=text,
            provider=self.name,
            model=settings.bedrock_model_id,
            input_tokens=int(usage.get("inputTokens") or 0),
            output_tokens=int(usage.get("outputTokens") or 0),
        )
