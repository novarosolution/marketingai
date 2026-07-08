"""Speech-to-text via Groq Whisper (free tier)."""

from __future__ import annotations

import logging

import httpx

from app.config import settings
from app.services.ai_service import AIServiceError

logger = logging.getLogger(__name__)


async def transcribe_audio(
    content: bytes,
    *,
    filename: str = "audio.webm",
    mime_type: str = "audio/webm",
) -> dict:
    """Transcribe audio bytes; returns {text, language, provider}."""
    if not settings.groq_configured():
        return {
            "text": "[MOCK transcript] Customer asked about pricing for the detox program.",
            "language": "en",
            "provider": "mock",
            "mock": True,
        }

    model = getattr(settings, "groq_whisper_model", "whisper-large-v3")
    async with httpx.AsyncClient(timeout=120) as client:
        res = await client.post(
            "https://api.groq.com/openai/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {settings.groq_api_key}"},
            files={"file": (filename, content, mime_type)},
            data={"model": model, "response_format": "json"},
        )
        if res.status_code == 429:
            raise AIServiceError("Groq Whisper rate limited", status_code=429)
        if res.status_code >= 400:
            raise AIServiceError(f"Groq Whisper error {res.status_code}: {res.text[:200]}")
        data = res.json()

    return {
        "text": (data.get("text") or "").strip(),
        "language": data.get("language", "en"),
        "provider": "groq",
        "mock": False,
    }
