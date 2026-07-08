"""Optional local open-model phrasing for Novaro-only mode (self-hosted, default OFF)."""

from __future__ import annotations

import logging

from app.config import settings

logger = logging.getLogger(__name__)


async def phrase_with_local_model(text: str) -> str:
    """
    Rephrase retrieved knowledge using a self-hosted model.
    Requires NOVARO_LOCAL_COMPOSE_URL to be set (e.g. Ollama / llama.cpp endpoint).
    """
    url = settings.novaro_local_compose_url.strip()
    if not url:
        raise RuntimeError("Local compose URL not configured")

    import httpx

    prompt = (
        "Rephrase the following retrieved knowledge into natural prose. "
        "Do NOT add new facts — only rephrase what is given.\n\n"
        f"{text}"
    )
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            url,
            json={
                "model": settings.novaro_local_compose_model,
                "prompt": prompt,
                "stream": False,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        out = data.get("response") or data.get("text") or data.get("content") or ""
        if not out.strip():
            raise RuntimeError("Empty local model response")
        return out.strip()
