"use client";

import { cn } from "@/lib/cn";
import type { AITrace, OrchestratorStep } from "@/lib/types";

const STEP_LABELS: Record<string, string> = {
  recall: "Recall",
  understand: "Understand",
  gather: "Gather",
  compose: "Compose",
  verify: "Verify",
  learn: "Learn",
};

const STATUS_STYLE: Record<string, string> = {
  hit: "bg-status-green/20 text-status-green",
  pass: "bg-status-green/15 text-status-green",
  stored: "bg-status-green/15 text-status-green",
  miss: "bg-navy-deep/50 text-text-muted",
  skipped: "bg-navy-deep/40 text-text-muted",
  warn: "bg-status-amber/20 text-status-amber",
  done: "bg-accent-royal/15 text-accent-cyan",
};

type Props = {
  trace?: AITrace | null;
  className?: string;
};

/** Visible orchestration path — recall / search / tools / model used. */
export function OrchestratorPath({ trace, className }: Props) {
  const steps = trace?.orchestratorSteps ?? [];
  if (!steps.length && !trace?.orchestratorPath) return null;

  return (
    <details
      className={cn(
        "rounded-card border border-border-hairline bg-navy-deep/30 text-[11px]",
        className
      )}
      data-testid="orchestrator-path"
      open={steps.some((s) => s.status === "warn")}
    >
      <summary className="cursor-pointer px-3 py-2 text-text-muted">
        Path:{" "}
        <span className="text-text-secondary">{trace?.orchestratorPath || "Orchestrated"}</span>
        {trace?.reasoningPath ? (
          <span
            className={cn(
              "ml-2 rounded-full px-2 py-0.5 text-[10px] font-medium",
              trace.reasoningPath === "complex"
                ? "bg-accent-royal/20 text-accent-cyan"
                : "bg-navy-deep/50 text-text-muted"
            )}
          >
            {trace.reasoningPath === "complex" ? "Reasoned" : "Quick answer"}
          </span>
        ) : null}
        {trace?.selfCheckFlags?.length ? (
          <span className="ml-1 text-status-amber">· {trace.selfCheckFlags.length} unverified</span>
        ) : null}
      </summary>
      {steps.length > 0 ? (
        <ol className="space-y-1.5 border-t border-border-hairline px-3 py-2">
          {steps.map((s, i) => (
            <StepRow key={`${s.step}-${i}`} step={s} />
          ))}
        </ol>
      ) : null}
    </details>
  );
}

function StepRow({ step }: { step: OrchestratorStep }) {
  const label = STEP_LABELS[step.step] || step.step;
  const status = step.status || "done";
  return (
    <li className="flex flex-wrap items-start gap-2">
      <span
        className={cn(
          "rounded-full px-2 py-0.5 text-[10px] font-medium capitalize",
          STATUS_STYLE[status] || STATUS_STYLE.done
        )}
      >
        {label}
      </span>
      {step.intent ? (
        <span className="text-text-muted">
          intent: <strong className="text-text-secondary">{step.intent}</strong>
        </span>
      ) : null}
      {step.finalProvider || step.provider ? (
        <span className="text-text-muted">
          model:{" "}
          <strong className="text-text-secondary">
            {step.draftProvider && step.finalProvider && step.draftProvider !== step.finalProvider
              ? `${step.draftProvider} → ${step.finalProvider}`
              : step.finalProvider || step.provider}
          </strong>
        </span>
      ) : null}
      {step.web ? <span className="text-accent-cyan">web search</span> : null}
      {step.tools?.length ? (
        <span className="text-accent-cyan">{step.tools.length} tool(s)</span>
      ) : null}
      {step.image ? <span className="text-accent-cyan">image gen</span> : null}
      {step.detail ? <span className="text-text-muted w-full">{step.detail}</span> : null}
    </li>
  );
}
