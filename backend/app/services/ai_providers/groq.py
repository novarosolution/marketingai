"""Groq free-tier text provider (Llama)."""

from __future__ import annotations

import httpx

from app.config import settings
from app.services.ai_providers.base import TextGenerateResult, TextProvider
from app.services.ai_service import AIServiceError


class GroqProvider(TextProvider):
    name = "groq"
    tier = "free"

    def is_available(self) -> bool:
        return settings.groq_configured()

    async def generate_text(
        self,
        prompt: str,
        *,
        system: str = "",
        max_tokens: int = 1200,
    ) -> TextGenerateResult:
        if not self.is_available():
            raise AIServiceError("Groq not configured", status_code=503)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        async with httpx.AsyncClient(timeout=60) as client:
            res = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.groq_model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                },
            )
            if res.status_code == 429:
                raise AIServiceError("Groq rate limited", status_code=429)
            if res.status_code >= 400:
                raise AIServiceError(f"Groq error {res.status_code}: {res.text[:200]}")
            data = res.json()
        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage") or {}
        return TextGenerateResult(
            text=text.strip(),
            provider=self.name,
            model=settings.groq_model,
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
        )
