#!/usr/bin/env python3
"""Demo — multi-model cascade: 3-model compare, merge, draft+finalize, fallback badges."""

from __future__ import annotations

import asyncio
import os
import sys
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bson import ObjectId

from app.services.ai_cascade import cascade_generate_text
from app.services.ai_compare import compare_text_models, merge_text_results
from app.services.ai_providers.base import TextGenerateResult
from app.services.ai_task_routing import get_task_routing, provider_display_name
from tests.fake_mongo import FakeDB

PROMPT = "Write a 2-sentence Instagram caption for our Seasonal Detox Program."


def _badge(mode: str, *, draft: str | None = None, final: str | None = None, model: str = "") -> str:
    labels = {
        "draft+finalize": "Free draft → Premium finalize",
        "free-only": "Free only",
        "claude-only": "Premium only",
        "forced": "Forced model",
        "compare": "Multi-AI compare",
        "merged": "Merged result",
    }
    parts = [f"[{labels.get(mode, mode)}]"]
    if mode == "draft+finalize" and draft and final:
        parts.append(f"Drafted by {draft} → Finalized by {final}")
    elif final:
        parts.append(f"{final}{f' · {model}' if model else ''}")
    return " ".join(parts)


def _print_routing(feature: str) -> None:
    r = get_task_routing(feature)
    print(f"Task: {feature}")
    print(f"  Best model map: {r.recommended_label} — {r.recommended_reason}")
    print(f"  Draft chain: {' → '.join(r.draft_providers)}")
    print(f"  Default mode: {r.default_mode}\n")


async def _demo_compare_merge(db, team_id) -> None:
    outputs = {
        "groq": "🌿 Reset with our doctor-led Seasonal Detox — evidence-informed Ayurveda in Pune.",
        "gemini": "Seasonal Detox Program: Panchakarma specialist care. Book your consultation today.",
        "bedrock": "Doctor-led detox at Sahaj Clinic — warm, trustworthy wellness. DM to learn more.",
    }

    async def fake_run(pid, prompt, *, system, max_tokens):
        return TextGenerateResult(
            text=outputs[pid],
            provider=pid,
            model=f"{pid}-demo",
            input_tokens=12,
            output_tokens=28,
        )

    with patch("app.services.ai_compare._run_text_provider", side_effect=fake_run):
        compare = await compare_text_models(
            db,
            prompt=PROMPT,
            providers=["groq", "gemini", "bedrock"],
            feature="social",
            team_id=team_id,
        )

    print("=" * 60)
    print("MULTI-AI COMPARE — same prompt across 3 models")
    print("=" * 60)
    print(f"Prompt: {PROMPT}\n")

    drafts_for_merge = []
    for r in compare["results"]:
        label = r.get("providerLabel") or provider_display_name(r["provider"])
        badge = _badge("compare", final=r["provider"], model=r.get("model", ""))
        print(f"── {label} {badge}")
        if r["ok"]:
            print(f"   {r['output']}")
            print(f"   ({r['latencyMs']}ms)\n")
            drafts_for_merge.append(
                {"provider": r["provider"], "providerLabel": label, "output": r["output"]}
            )
        else:
            print(f"   FAILED: {r.get('error')}\n")

    merged_final = TextGenerateResult(
        text=(
            "🌿 Doctor-led Seasonal Detox at Sahaj Clinic — evidence-informed Ayurveda "
            "from our Panchakarma team. DM to book your consultation."
        ),
        provider="bedrock",
        model="amazon.nova-lite-v1:0",
        input_tokens=80,
        output_tokens=35,
    )

    with patch(
        "app.services.ai_compare.generate_finalize_text",
        new_callable=AsyncMock,
        return_value=merged_final,
    ):
        merged = await merge_text_results(
            db,
            drafts=drafts_for_merge,
            prompt=PROMPT,
            feature="social",
            team_id=team_id,
        )

    print("=" * 60)
    print("MERGED RESULT (Bedrock/Claude finalize)")
    print("=" * 60)
    print(_badge("merged", final=merged["mergedBy"], model=merged["mergedModel"]))
    print(f"Sources: {', '.join(merged['sourceProviders'])}")
    print(f"\n{merged['output']}\n")


async def _demo_draft_finalize(db, team_id) -> None:
    draft = TextGenerateResult(
        text="Try detox program. Good for health. Book now maybe?",
        provider="groq",
        model="llama-3.3-70b",
        input_tokens=40,
        output_tokens=25,
    )
    final = TextGenerateResult(
        text=(
            "🌿 Seasonal Detox Program — doctor-led, evidence-informed Ayurveda. "
            "Book your Panchakarma consultation at Sahaj Clinic."
        ),
        provider="bedrock",
        model="amazon.nova-lite-v1:0",
        input_tokens=90,
        output_tokens=32,
    )

    with patch(
        "app.services.ai_cascade.get_team_ai_settings",
        new_callable=AsyncMock,
    ) as settings_mock, patch(
        "app.services.ai_cascade.is_near_claude_budget",
        new_callable=AsyncMock,
        return_value=(False, 8.0),
    ), patch(
        "app.services.ai_prompts.apply_versioned_system",
        new_callable=AsyncMock,
        return_value=("", {}),
    ), patch(
        "app.services.ai_cascade._draft_with_chain",
        new_callable=AsyncMock,
        return_value=(draft, [{"provider": "groq", "ok": True}], []),
    ), patch(
        "app.services.ai_cascade.generate_finalize_text",
        new_callable=AsyncMock,
        return_value=final,
    ), patch(
        "app.services.brain.interactions.ensure_trace_interaction",
        new_callable=AsyncMock,
        side_effect=lambda *a, **kw: kw.get("trace", {}),
    ):
        from app.models.ai_settings import AISettings

        settings_mock.return_value = AISettings()
        text, trace = await cascade_generate_text(
            db,
            PROMPT,
            system="Brand: Sahaj Clinic, warm clinical tone.",
            feature="social",
            team_id=team_id,
            skip_brain=True,
        )

    print("=" * 60)
    print("DRAFT + FINALIZE CASCADE")
    print("=" * 60)
    print(_badge(
        trace["mode"],
        draft=trace.get("draftProvider"),
        final=trace.get("finalProvider"),
        model=trace.get("finalModel", ""),
    ))
    print(f"Budget used: {trace.get('budgetUsedPct', 0)}%")
    print(f"\n{text}\n")


async def _demo_fallback() -> None:
    from app.services.ai_cascade import _draft_with_chain
    from app.services.ai_service import AIServiceError

    groq_ok = TextGenerateResult(
        text="Fallback caption after rate limit.",
        provider="groq",
        model="llama-3.3-70b",
        input_tokens=10,
        output_tokens=15,
    )

    class FailGemini:
        def is_available(self):
            return True

        async def generate_text(self, *a, **kw):
            raise AIServiceError("Rate limit exceeded", status_code=429)

    class OkGroq:
        def is_available(self):
            return True

        async def generate_text(self, *a, **kw):
            return groq_ok

    with patch("app.services.ai_cascade.TEXT_PROVIDER_CLASSES", {"gemini": FailGemini, "groq": OkGroq}), patch(
        "app.services.ai_cascade.ClaudeProvider"
    ):
        result, chain, subs = await _draft_with_chain(
            PROMPT,
            system="",
            max_tokens=200,
            provider_order=["gemini", "groq"],
        )

    print("=" * 60)
    print("FALLBACK CHAIN (rate-limit substitution)")
    print("=" * 60)
    for step in chain:
        status = "ok" if step.get("ok") else step.get("error", "skipped")
        print(f"  • {step['provider']}: {status}")
    for s in subs:
        print(f"  ⚠ {s}")
    print(_badge("free-only", final=result.provider, model=result.model))
    print(f"\n{result.text}\n")


async def main() -> None:
    db = FakeDB()
    team_id = ObjectId()

    print("=" * 60)
    print("NOVARO MULTI-MODEL CASCADE DEMO")
    print("=" * 60)
    print("Free models draft first · Bedrock/Claude finalize high-stakes\n")

    _print_routing("social")
    await _demo_compare_merge(db, team_id)
    await _demo_draft_finalize(db, team_id)
    await _demo_fallback()

    print("Usage tracking: Settings → AI → Usage (tokens by provider/feature, budget %)")
    print("Model picker: Auto or force Groq/Gemini/Bedrock/Claude per feature")
    print("\nDone — cascade demo complete.")


if __name__ == "__main__":
    asyncio.run(main())
