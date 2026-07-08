"""Claude text provider (premium)."""

from __future__ import annotations

from app.config import settings
from app.services.ai_providers.base import TextGenerateResult, TextProvider
from app.services.ai_service import AIServiceError, async_call_claude, claude_invoke_available


class ClaudeProvider(TextProvider):
    name = "claude"
    tier = "premium"

    def is_available(self) -> bool:
        return claude_invoke_available()

    async def generate_text(
        self,
        prompt: str,
        *,
        system: str = "",
        max_tokens: int = 1200,
    ) -> TextGenerateResult:
        if not self.is_available():
            raise AIServiceError("Claude not configured", status_code=503)
        text = await async_call_claude(
            [{"role": "user", "content": prompt}],
            system=system or "You are a helpful assistant.",
            max_tokens=max_tokens,
        )
        est_out = max(1, len(text.split()))
        est_in = max(1, len(prompt.split()) + len(system.split()))
        return TextGenerateResult(
            text=text,
            provider=self.name,
            model=settings.anthropic_model,
            input_tokens=est_in,
            output_tokens=est_out,
            mock=False,
        )
