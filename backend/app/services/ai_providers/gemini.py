"""Gemini free-tier text provider."""

from __future__ import annotations

import httpx

from app.config import settings
from app.services.ai_providers.base import TextGenerateResult, TextProvider
from app.services.ai_service import AIServiceError


class GeminiProvider(TextProvider):
    name = "gemini"
    tier = "free"

    def is_available(self) -> bool:
        return settings.gemini_configured()

    async def generate_text(
        self,
        prompt: str,
        *,
        system: str = "",
        max_tokens: int = 1200,
    ) -> TextGenerateResult:
        if not self.is_available():
            raise AIServiceError("Gemini not configured", status_code=503)
        model = settings.gemini_model
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            f"?key={settings.gemini_api_key}"
        )
        parts = [{"text": prompt}]
        body: dict = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"maxOutputTokens": max_tokens},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        async with httpx.AsyncClient(timeout=60) as client:
            res = await client.post(url, json=body)
            if res.status_code == 429:
                raise AIServiceError("Gemini rate limited", status_code=429)
            if res.status_code >= 400:
                raise AIServiceError(f"Gemini error {res.status_code}: {res.text[:200]}")
            data = res.json()
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as exc:
            raise AIServiceError("Gemini returned empty response") from exc
        usage = data.get("usageMetadata") or {}
        return TextGenerateResult(
            text=text.strip(),
            provider=self.name,
            model=model,
            input_tokens=int(usage.get("promptTokenCount") or 0),
            output_tokens=int(usage.get("candidatesTokenCount") or 0),
        )
