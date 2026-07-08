"""Multi-AI compare, parallel runs, and merge."""

from __future__ import annotations

import asyncio
import time
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.ai_cascade import cascade_generate_text
from app.services.ai_client_context import build_client_system, prepare_client_ai
from app.services.ai_providers.base import TextGenerateResult
from app.services.ai_providers.registry import (
    TEXT_PROVIDER_CLASSES,
    generate_finalize_text,
    generate_image_with_fallback,
)
from app.services.ai_providers.bedrock import BedrockProvider
from app.services.ai_providers.claude import ClaudeProvider
from app.services.ai_service import AIServiceError
from app.services.ai_settings_service import log_model_call
from app.services.ai_task_routing import provider_display_name

MERGE_RULES = """
You are merging multiple AI drafts into one best answer.
Take the strongest parts from each draft. Match brand voice exactly.
Never claim messages were sent or money was spent. Output ONLY the merged result.
"""


async def _run_text_provider(
    provider_id: str,
    prompt: str,
    *,
    system: str,
    max_tokens: int,
) -> TextGenerateResult:
    if provider_id == "claude":
        p = ClaudeProvider()
    elif provider_id == "bedrock":
        p = BedrockProvider()
    else:
        cls = TEXT_PROVIDER_CLASSES.get(provider_id)
        if not cls:
            raise AIServiceError(f"Unknown provider: {provider_id}", status_code=400)
        p = cls()
    if not p.is_available():
        raise AIServiceError(f"{provider_display_name(provider_id)} not available", status_code=503)
    return await p.generate_text(prompt, system=system, max_tokens=max_tokens)


async def compare_text_models(
    db: AsyncIOMotorDatabase,
    *,
    prompt: str,
    system: str = "",
    providers: list[str],
    max_tokens: int = 1200,
    feature: str = "compare",
    team_id=None,
    client_id: str | None = None,
    user_id=None,
) -> dict[str, Any]:
    """Run the same prompt across multiple text providers in parallel."""
    unique = []
    for p in providers:
        if p not in unique and p != "auto":
            unique.append(p)
    if not unique:
        unique = ["groq", "gemini", "bedrock"]

    async def one(pid: str) -> dict[str, Any]:
        t0 = time.perf_counter()
        try:
            result = await _run_text_provider(pid, prompt, system=system, max_tokens=max_tokens)
            ms = int((time.perf_counter() - t0) * 1000)
            await log_model_call(
                db,
                team_id=team_id,
                client_id=client_id,
                feature=feature,
                mode="compare",
                provider=result.provider,
                model=result.model,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
                stage="compare",
                user_id=user_id,
            )
            return {
                "provider": result.provider,
                "model": result.model,
                "providerLabel": provider_display_name(result.provider),
                "output": result.text,
                "latencyMs": ms,
                "ok": True,
                "error": None,
            }
        except Exception as exc:
            ms = int((time.perf_counter() - t0) * 1000)
            return {
                "provider": pid,
                "model": "",
                "providerLabel": provider_display_name(pid),
                "output": "",
                "latencyMs": ms,
                "ok": False,
                "error": str(exc)[:200],
            }

    results = await asyncio.gather(*[one(p) for p in unique[:5]])
    return {
        "results": list(results),
        "feature": feature,
        "mode": "compare",
    }


async def merge_text_results(
    db: AsyncIOMotorDatabase,
    *,
    drafts: list[dict[str, str]],
    prompt: str,
    system: str = "",
    max_tokens: int = 1500,
    feature: str = "compare",
    team_id=None,
    client_id: str | None = None,
    user_id=None,
) -> dict[str, Any]:
    """Bedrock/Claude merges multiple drafts into one polished answer."""
    t0 = time.perf_counter()
    parts = []
    for i, d in enumerate(drafts, 1):
        label = d.get("providerLabel") or d.get("provider", f"Draft {i}")
        parts.append(f"--- {label} ---\n{d.get('output', '')}")
    merge_prompt = (
        f"ORIGINAL TASK:\n{prompt}\n\n"
        f"DRAFTS TO MERGE:\n\n" + "\n\n".join(parts) + "\n\nProduce the single best merged version."
    )
    try:
        result = await generate_finalize_text(
            merge_prompt,
            system=f"{system}\n\n{MERGE_RULES}".strip(),
            max_tokens=max_tokens,
        )
    except AIServiceError:
        text, trace = await cascade_generate_text(
            db,
            merge_prompt,
            system=f"{system}\n\n{MERGE_RULES}",
            max_tokens=max_tokens,
            feature=feature,
            team_id=team_id,
            client_id=client_id,
            user_id=user_id,
        )
        ms = int((time.perf_counter() - t0) * 1000)
        return {
            "output": text,
            "mergedBy": trace.get("finalProvider", "cascade"),
            "mergedModel": trace.get("finalModel", ""),
            "latencyMs": ms,
            "mode": "merged",
            "sourceProviders": [d.get("provider") for d in drafts],
            "trace": trace,
        }

    ms = int((time.perf_counter() - t0) * 1000)
    await log_model_call(
        db,
        team_id=team_id,
        client_id=client_id,
        feature=feature,
        mode="merged",
        provider=result.provider,
        model=result.model,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        stage="merge",
        user_id=user_id,
    )
    return {
        "output": result.text,
        "mergedBy": result.provider,
        "mergedModel": result.model,
        "latencyMs": ms,
        "mode": "merged",
        "sourceProviders": [d.get("provider") for d in drafts],
        "trace": {
            "mode": "merged",
            "finalProvider": result.provider,
            "finalModel": result.model,
            "sourceProviders": [d.get("provider") for d in drafts],
        },
    }


async def compare_image_models(
    *,
    prompt: str,
    providers: list[str],
    width: int = 512,
    height: int = 512,
) -> dict[str, Any]:
    """Generate the same prompt across selected image providers."""
    from app.services.ai_providers.registry import IMAGE_CHAIN

    name_to_cls = {cls().name: cls for cls in IMAGE_CHAIN}
    targets = [p for p in providers if p in name_to_cls][:4]
    if not targets:
        targets = ["pollinations"]

    async def one(name: str, slot: int = 0) -> dict[str, Any]:
        t0 = time.perf_counter()
        cls = name_to_cls.get(name)
        if not cls:
            return {"provider": name, "ok": False, "error": "Unknown provider", "latencyMs": 0}
        provider = cls()
        if not provider.is_available():
            return {"provider": name, "ok": False, "error": "Not configured", "latencyMs": 0}
        try:
            seed = 42 + slot * 9973 if name == "pollinations" else None
            result = await provider.generate_image(prompt, width=width, height=height, seed=seed)
            ms = int((time.perf_counter() - t0) * 1000)
            import base64

            b64 = base64.b64encode(result.image_bytes).decode("ascii")
            mime = result.mime_type
            model_label = result.model
            if seed is not None:
                model_label = f"{result.model} · seed {seed}"
            return {
                "provider": result.provider,
                "model": model_label,
                "providerLabel": provider_display_name(result.provider),
                "imageBase64": b64,
                "mimeType": mime,
                "latencyMs": ms,
                "ok": True,
                "error": None,
            }
        except Exception as exc:
            ms = int((time.perf_counter() - t0) * 1000)
            return {
                "provider": name,
                "ok": False,
                "error": str(exc)[:200],
                "latencyMs": ms,
            }

    results = await asyncio.gather(*[one(p, i) for i, p in enumerate(targets)])
    return {"results": list(results), "mode": "compare", "prompt": prompt}
