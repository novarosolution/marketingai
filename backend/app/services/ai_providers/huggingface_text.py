"""Hugging Face router — OpenAI-compatible chat (Kimi, etc.)."""

from __future__ import annotations

import httpx

from app.config import settings
from app.services.ai_providers.base import TextGenerateResult, TextProvider
from app.services.ai_service import AIServiceError

HF_ROUTER_URL = "https://router.huggingface.co/v1/chat/completions"


class HuggingFaceTextProvider(TextProvider):
    name = "huggingface_text"
    tier = "free"

    def is_available(self) -> bool:
        return settings.huggingface_configured()

    async def generate_text(
        self,
        prompt: str,
        *,
        system: str = "",
        max_tokens: int = 1200,
    ) -> TextGenerateResult:
        if not self.is_available():
            raise AIServiceError("Hugging Face not configured (set HF_TOKEN)", status_code=503)

        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        model = settings.huggingface_text_model

        async with httpx.AsyncClient(timeout=90) as client:
            res = await client.post(
                HF_ROUTER_URL,
                headers={
                    "Authorization": f"Bearer {settings.huggingface_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                },
            )
            if res.status_code == 429:
                raise AIServiceError("Hugging Face rate limited", status_code=429)
            if res.status_code >= 400:
                raise AIServiceError(
                    f"Hugging Face router error {res.status_code}: {res.text[:200]}"
                )
            data = res.json()

        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        text = (message.get("content") or "").strip()
        if not text:
            raise AIServiceError("Hugging Face returned empty response", status_code=502)

        usage = data.get("usage") or {}
        return TextGenerateResult(
            text=text,
            provider=self.name,
            model=model,
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
        )
