"""Mock text provider for graceful degradation."""

from __future__ import annotations

from app.services.ai_providers.base import TextGenerateResult, TextProvider


class MockTextProvider(TextProvider):
    name = "mock"
    tier = "free"

    def is_available(self) -> bool:
        return True

    async def generate_text(
        self,
        prompt: str,
        *,
        system: str = "",
        max_tokens: int = 1200,
    ) -> TextGenerateResult:
        snippet = prompt[:120].replace("\n", " ")
        return TextGenerateResult(
            text=(
                f"[MOCK AI — configure ANTHROPIC_API_KEY or a free provider key]\n"
                f"Draft based on: {snippet}…"
            ),
            provider=self.name,
            model="mock",
            input_tokens=len(prompt.split()),
            output_tokens=40,
            mock=True,
        )
