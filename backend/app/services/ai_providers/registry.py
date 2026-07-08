"""Provider registry, fallback chains, and status table."""

from __future__ import annotations

import asyncio
import logging
from typing import Type

from app.services.ai_providers.base import ImageGenerateResult, TextGenerateResult, TextProvider
from app.services.ai_providers.bedrock import BedrockProvider, bedrock_invoke_available
from app.services.ai_providers.bedrock_image import BedrockImageProvider
from app.services.ai_providers.claude import ClaudeProvider
from app.services.ai_providers.cloudflare import CloudflareProvider
from app.services.ai_providers.fal_image import FalImageProvider
from app.services.ai_providers.gemini import GeminiProvider
from app.services.ai_providers.groq import GroqProvider
from app.services.ai_providers.huggingface import HuggingFaceProvider
from app.services.ai_providers.huggingface_text import HuggingFaceTextProvider
from app.services.ai_providers.mock_text import MockTextProvider
from app.services.ai_providers.openrouter import OpenRouterProvider
from app.services.ai_providers.pollinations import PollinationsProvider
from app.services.ai_service import AIServiceError

logger = logging.getLogger(__name__)

TEXT_PROVIDER_CLASSES: dict[str, Type[TextProvider]] = {
    "bedrock": BedrockProvider,
    "groq": GroqProvider,
    "gemini": GeminiProvider,
    "huggingface_text": HuggingFaceTextProvider,
    "openrouter": OpenRouterProvider,
}

DEFAULT_FREE_TEXT_ORDER = ["bedrock", "groq", "gemini", "huggingface_text", "openrouter"]
FREE_TEXT_CHAIN = [TEXT_PROVIDER_CLASSES[n] for n in DEFAULT_FREE_TEXT_ORDER]
PREMIUM_TEXT = ClaudeProvider
IMAGE_CHAIN = [PollinationsProvider, HuggingFaceProvider, CloudflareProvider]

_PREMIUM_IMAGE = (FalImageProvider, BedrockImageProvider)
_STANDARD_BEST = (CloudflareProvider, FalImageProvider, BedrockImageProvider)
_FALLBACK_IMAGE = (PollinationsProvider, HuggingFaceProvider, CloudflareProvider)


def build_image_chain(*, premium: bool = False) -> list[Type[ImageProvider]]:
    """
    Image render chain (text models never render — they craft prompts only):
    premium/HD: paid (Fal/Bedrock) → Pollinations → HF FLUX → Cloudflare
    standard: best configured → Pollinations → HF FLUX → Cloudflare
    Pollinations is always included — keyless reliable fallback.
    """
    chain: list[Type[ImageProvider]] = []
    seen: set[str] = set()

    def _add(cls: Type[ImageProvider], *, force: bool = False) -> None:
        name = cls().name
        if name in seen:
            return
        if force or cls().is_available() or cls is PollinationsProvider:
            chain.append(cls)
            seen.add(name)

    if premium:
        for cls in _PREMIUM_IMAGE:
            _add(cls)
    else:
        for cls in _STANDARD_BEST:
            _add(cls)
    for cls in _FALLBACK_IMAGE:
        _add(cls, force=cls is PollinationsProvider)
    return chain or [PollinationsProvider]


def default_free_text_provider_order() -> list[str]:
    """Groq/Gemini first unless Bedrock is explicitly preferred."""
    from app.config import settings

    free = ["groq", "gemini", "huggingface_text", "openrouter"]
    if bedrock_invoke_available():
        if settings.bedrock_prefer_over_claude:
            return ["bedrock", *free]
        return [*free, "bedrock"]
    return free


def normalize_provider_order(order: list[str]) -> list[str]:
    """Drop blocked Bedrock; move it last when not preferred."""
    from app.config import settings

    seen: set[str] = set()
    deduped: list[str] = []
    for name in order:
        if name in seen:
            continue
        if name == "bedrock" and not bedrock_invoke_available():
            continue
        deduped.append(name)
        seen.add(name)

    if not deduped:
        return default_free_text_provider_order()

    if settings.bedrock_prefer_over_claude:
        return deduped

    without_bedrock = [p for p in deduped if p != "bedrock"]
    if bedrock_invoke_available() and "bedrock" in deduped:
        return without_bedrock + ["bedrock"]
    return without_bedrock or default_free_text_provider_order()


def build_free_text_chain(order: list[str] | None = None) -> list[Type[TextProvider]]:
    """Resolve provider order from team settings with sensible defaults."""
    names = order or default_free_text_provider_order()
    chain: list[Type[TextProvider]] = []
    seen: set[str] = set()
    for name in names:
        cls = TEXT_PROVIDER_CLASSES.get(name)
        if cls and name not in seen:
            chain.append(cls)
            seen.add(name)
    for name in default_free_text_provider_order():
        cls = TEXT_PROVIDER_CLASSES.get(name)
        if cls and name not in seen:
            chain.append(cls)
            seen.add(name)
    return chain


def provider_status_table() -> list[dict[str, str]]:
    rows = []
    for cls in [ClaudeProvider, BedrockProvider, GroqProvider, GeminiProvider, HuggingFaceTextProvider, OpenRouterProvider]:
        p = cls()
        rows.append({"provider": p.name, "type": "text", "status": "LIVE" if p.is_available() else "MOCK"})
    for cls in [BedrockImageProvider, PollinationsProvider, HuggingFaceProvider, CloudflareProvider]:
        p = cls()
        status = "LIVE" if p.is_available() else "MOCK"
        if p.name == "pollinations":
            status = "LIVE"
        rows.append({"provider": p.name, "type": "image", "status": status})
    return rows


async def _try_text_providers(
    providers: list,
    prompt: str,
    *,
    system: str,
    max_tokens: int,
) -> TextGenerateResult:
    last_err: Exception | None = None
    for cls in providers:
        provider = cls()
        if not provider.is_available():
            continue
        try:
            return await provider.generate_text(prompt, system=system, max_tokens=max_tokens)
        except AIServiceError as exc:
            last_err = exc
            if exc.status_code == 429:
                logger.warning("Text provider %s rate limited, trying next", provider.name)
                await asyncio.sleep(0.5)
                continue
            logger.warning("Text provider %s failed: %s", provider.name, exc)
            continue
        except Exception as exc:
            last_err = exc
            logger.warning("Text provider %s error: %s", provider.name, exc)
            continue
    if last_err:
        raise AIServiceError(str(last_err), status_code=getattr(last_err, "status_code", 502))
    return await MockTextProvider().generate_text(prompt, system=system, max_tokens=max_tokens)


async def generate_text_with_fallback(
    prompt: str,
    *,
    system: str = "",
    max_tokens: int = 1200,
    prefer_premium: bool = False,
    provider_order: list[str] | None = None,
) -> TextGenerateResult:
    from app.config import settings

    chain = build_free_text_chain(provider_order)
    if prefer_premium and not settings.bedrock_prefer_over_claude:
        claude = ClaudeProvider()
        if claude.is_available():
            try:
                return await claude.generate_text(prompt, system=system, max_tokens=max_tokens)
            except AIServiceError:
                pass
    return await _try_text_providers(chain, prompt, system=system, max_tokens=max_tokens)


async def generate_finalize_text(
    prompt: str,
    *,
    system: str = "",
    max_tokens: int = 1200,
) -> TextGenerateResult:
    """Polish step — Bedrock first when AWS prefer mode is on, else Claude."""
    from app.config import settings

    if settings.bedrock_prefer_over_claude:
        bedrock = BedrockProvider()
        if bedrock.is_available():
            try:
                return await bedrock.generate_text(prompt, system=system, max_tokens=max_tokens)
            except AIServiceError:
                pass
    claude = ClaudeProvider()
    if claude.is_available():
        try:
            return await claude.generate_text(prompt, system=system, max_tokens=max_tokens)
        except AIServiceError:
            pass
    return await generate_text_with_fallback(prompt, system=system, max_tokens=max_tokens)


async def generate_text_claude(
    prompt: str,
    *,
    system: str = "",
    max_tokens: int = 1200,
) -> TextGenerateResult:
    from app.config import settings

    if settings.bedrock_prefer_over_claude:
        bedrock = BedrockProvider()
        if bedrock.is_available():
            try:
                return await bedrock.generate_text(prompt, system=system, max_tokens=max_tokens)
            except AIServiceError:
                pass
    claude = ClaudeProvider()
    if claude.is_available():
        return await claude.generate_text(prompt, system=system, max_tokens=max_tokens)
    return await _try_text_providers(FREE_TEXT_CHAIN, prompt, system=system, max_tokens=max_tokens)


async def generate_chat_text(
    messages: list[dict[str, str]],
    *,
    system: str = "",
    max_tokens: int = 1200,
) -> TextGenerateResult:
    from app.config import settings

    if settings.bedrock_prefer_over_claude:
        bedrock = BedrockProvider()
        if bedrock.is_available():
            try:
                return await bedrock.generate_from_messages(
                    messages, system=system, max_tokens=max_tokens
                )
            except AIServiceError:
                pass
    claude = ClaudeProvider()
    if claude.is_available():
        user_parts = [m["content"] for m in messages if m.get("role") == "user"]
        prompt = user_parts[-1] if user_parts else ""
        try:
            return await claude.generate_text(prompt, system=system, max_tokens=max_tokens)
        except AIServiceError:
            pass
    return await _try_text_providers(
        build_free_text_chain(), "Continue the conversation.", system=system, max_tokens=max_tokens
    )


def _humanize_image_error(provider: str, exc: Exception) -> str:
    msg = str(exc)
    lower = msg.lower()
    if provider == "bedrock":
        if "accessdenied" in lower or "not authorized" in lower:
            return "Bedrock model access not enabled — open AWS Bedrock console → Model access"
        if "validationexception" in lower or "model not found" in lower:
            return "Bedrock image model not available in this region"
        if "no module named 'boto3'" in lower:
            return "boto3 not installed on server"
    if provider == "pollinations":
        if "timeout" in lower or "timed out" in lower:
            return "Pollinations timed out — try a shorter prompt"
    return msg[:200]


async def generate_image_with_fallback(
    prompt: str,
    *,
    width: int = 1024,
    height: int = 1024,
    seed: int | None = None,
    negative_prompt: str = "",
    premium: bool = False,
) -> ImageGenerateResult:
    """Try best available → Pollinations → HF FLUX → Cloudflare. Never silent mock."""
    attempts: list[dict[str, object]] = []
    last_err: AIServiceError | None = None
    extra: dict[str, object] = {}
    if seed is not None:
        extra["seed"] = seed
    if negative_prompt:
        extra["negative_prompt"] = negative_prompt

    for cls in build_image_chain(premium=premium):
        provider = cls()
        name = provider.name
        if not provider.is_available():
            attempts.append({"provider": name, "ok": False, "skipped": True, "error": "Not configured"})
            continue
        try:
            result = await asyncio.wait_for(
                provider.generate_image(prompt, width=width, height=height, **extra),
                timeout=130.0,
            )
            if len(result.image_bytes) < 1000:
                raise AIServiceError(f"{name} returned invalid image data")
            attempts.append({"provider": name, "ok": True, "model": result.model})
            result.meta["attempts"] = attempts
            logger.info("Image generated via %s (%s)", name, result.model)
            return result
        except asyncio.TimeoutError:
            err_msg = f"{name} timed out after 130s"
            attempts.append({"provider": name, "ok": False, "error": err_msg})
            last_err = AIServiceError(err_msg, status_code=504)
            logger.warning("Image provider %s timed out", name)
        except AIServiceError as exc:
            err_msg = _humanize_image_error(name, exc)
            attempts.append({"provider": name, "ok": False, "error": err_msg})
            last_err = AIServiceError(err_msg, status_code=exc.status_code)
            logger.warning("Image provider %s failed: %s", name, err_msg)
            await asyncio.sleep(0.3)
        except Exception as exc:
            err_msg = _humanize_image_error(name, exc)
            attempts.append({"provider": name, "ok": False, "error": err_msg})
            last_err = AIServiceError(err_msg, status_code=502)
            logger.warning("Image provider %s error: %s", name, err_msg)
            await asyncio.sleep(0.3)

    summary = "; ".join(
        f"{a['provider']}: {a.get('error', 'failed')}"
        for a in attempts
        if not a.get("ok")
    )
    raise AIServiceError(
        f"Image generation failed after trying all providers. {summary}",
        status_code=last_err.status_code if last_err else 502,
    ) from last_err
