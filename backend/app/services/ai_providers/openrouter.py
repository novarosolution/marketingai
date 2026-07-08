"""OpenRouter optional text provider."""

from __future__ import annotations

import httpx

from app.config import settings
from app.services.ai_providers.base import TextGenerateResult, TextProvider
from app.services.ai_service import AIServiceError


class OpenRouterProvider(TextProvider):
    name = "openrouter"
    tier = "free"

    def is_available(self) -> bool:
        return settings.openrouter_configured()

    async def generate_text(
        self,
        prompt: str,
        *,
        system: str = "",
        max_tokens: int = 1200,
    ) -> TextGenerateResult:
        if not self.is_available():
            raise AIServiceError("OpenRouter not configured", status_code=503)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        async with httpx.AsyncClient(timeout=90) as client:
            res = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.openrouter_api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": settings.frontend_origin,
                    "X-Title": "Novaro AI",
                },
                json={
                    "model": settings.openrouter_model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                },
            )
            if res.status_code == 429:
                raise AIServiceError("OpenRouter rate limited", status_code=429)
            if res.status_code >= 400:
                raise AIServiceError(f"OpenRouter error {res.status_code}: {res.text[:200]}")
            data = res.json()
        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage") or {}
        return TextGenerateResult(
            text=text.strip(),
            provider=self.name,
            model=settings.openrouter_model,
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
        )
