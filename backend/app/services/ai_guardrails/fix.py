"""Re-generate AI output addressing guardrail issues — still requires human approval."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.ai import ContextUsedSummary
from app.models.ai_guardrails import GuardrailFixRequest, GuardrailFixResponse, GuardrailIssue
from app.services.ai_client_context import prepare_client_ai, build_client_system, ROLE_COPY
from app.services.ai_guardrails.runner import run_guardrails_on_output


FIX_RULES = """
You are fixing AI draft copy that failed quality guardrails.
Rules:
1. Address EVERY listed issue — do not repeat flagged phrases or unsupported stats.
2. Keep brand tone and do-say / don't-say lists. Use only facts from the knowledge base.
3. PROPOSE copy only — never claim messages were sent, posts published, or budget spent.
4. For email, include {{unsubscribe_url}} in the footer.
5. Return ONLY the corrected output text with no meta commentary.
"""


def _issues_block(issues: list[GuardrailIssue]) -> str:
    lines = ["GUARDRAIL ISSUES TO FIX:"]
    for i, issue in enumerate(issues, 1):
        lines.append(f"{i}. [{issue.kind}] {issue.message}")
        if issue.fix_hint:
            lines.append(f"   Fix: {issue.fix_hint}")
    return "\n".join(lines)


async def fix_guardrail_output(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    user_id,
    payload: GuardrailFixRequest,
    role: str = ROLE_COPY,
) -> GuardrailFixResponse:
    from app.services.ai_cascade import cascade_generate_text

    pkg = await prepare_client_ai(db, payload.client_id)
    system = build_client_system(role, pkg)
    system = f"{system}\n\n{FIX_RULES}"

    prompt = f"""Original draft:
---
{payload.text}
---

{_issues_block(payload.issues)}

Rewrite the draft fixing all issues. Content type: {payload.content_type}."""

    fixed, _trace = await cascade_generate_text(
        db,
        prompt,
        system=system,
        max_tokens=2000,
        feature=payload.feature,
        team_id=team_id,
        client_id=payload.client_id,
        user_id=user_id,
        skip_brain=True,
        force_mode="claude-only",
    )
    fixed = fixed.strip()

    guardrails = await run_guardrails_on_output(
        db,
        team_id=team_id,
        feature=payload.feature,
        output_text=fixed,
        client_id=payload.client_id,
        context_used=pkg.context_used if pkg.client_id else None,
        content_type=payload.content_type,
    )

    return GuardrailFixResponse(
        text=fixed,
        guardrails=guardrails,
        approvalNote="Review fixed draft before sending or publishing — guardrails are estimates.",
    )
