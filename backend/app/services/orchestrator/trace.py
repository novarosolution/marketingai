"""Visible orchestrator path on each answer."""

from __future__ import annotations

from typing import Any


def step(
    name: str,
    *,
    status: str = "done",
    detail: str = "",
    **extra: Any,
) -> dict[str, Any]:
    return {"step": name, "status": status, "detail": detail, **extra}


def build_path_summary(steps: list[dict[str, Any]]) -> str:
    labels: list[str] = []
    for s in steps:
        st = s.get("step", "")
        status = s.get("status", "")
        if st == "recall" and status == "hit":
            labels.append("Recalled from Brain")
        elif st == "recall":
            pass
        elif st == "understand":
            intent = s.get("intent", "")
            if intent:
                labels.append(f"Understood ({intent})")
        elif st == "gather" and s.get("web"):
            labels.append("Web search")
        elif st == "gather" and s.get("tools"):
            labels.append("Tools")
        elif st == "gather" and s.get("image"):
            labels.append("Image generation")
        elif st == "compose":
            draft = s.get("draftProvider")
            final = s.get("finalProvider") or s.get("provider")
            if draft and final and draft != final:
                labels.append(f"Drafted ({draft}) → {final}")
            elif final:
                labels.append(f"Composed ({final})")
        elif st == "verify" and status == "warn":
            labels.append("Guardrails flagged")
        elif st == "learn" and s.get("stored"):
            labels.append("Saved to Brain")
    return " · ".join(labels) if labels else "Orchestrated"


def merge_trace(
    base: dict[str, Any],
    *,
    steps: list[dict[str, Any]],
    intent: str = "",
    path: str = "",
) -> dict[str, Any]:
    out = {**base}
    out["orchestrator"] = True
    out["orchestratorSteps"] = steps
    out["orchestratorPath"] = path or build_path_summary(steps)
    if intent:
        out["intent"] = intent
    return out
