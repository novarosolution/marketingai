"use client";

import { cn } from "@/lib/cn";
import type { AITrace } from "@/lib/types";

type Props = {
  trace?: AITrace | null;
  modelProvider?: string;
  model?: string;
  className?: string;
};

const MODE_LABELS: Record<string, string> = {
  "draft+finalize": "Free draft → Premium finalize",
  "free-only": "Free only",
  "claude-only": "Premium only",
  forced: "Forced model",
  compare: "Multi-AI compare",
  merged: "Merged result",
};

export function AiModelBadge({ trace, modelProvider, model, className }: Props) {
  const mode = trace?.mode || "unknown";
  const draft = trace?.draftProvider;
  const finalP = trace?.finalProvider || modelProvider;
  const finalM = trace?.finalModel || model;
  const latency = trace?.latencyMs;

  return (
    <div className={cn("space-y-1", className)} data-testid="ai-model-badge">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="rounded-full bg-accent-royal/15 px-2 py-0.5 text-[10px] font-medium text-accent-cyan">
          {MODE_LABELS[mode] || mode}
        </span>
        {mode === "draft+finalize" && draft && finalP ? (
          <span className="text-[10px] text-text-secondary">
            Drafted by <strong>{draft}</strong>
            {trace?.draftModel ? ` · ${trace.draftModel}` : ""} → Finalized by{" "}
            <strong>{finalP}</strong>
            {finalM ? ` · ${finalM}` : ""}
          </span>
        ) : finalP ? (
          <span className="text-[10px] text-text-secondary">
            <strong>{finalP}</strong>
            {finalM ? ` · ${finalM}` : ""}
          </span>
        ) : null}
        {latency != null && latency > 0 ? (
          <span className="text-[10px] text-text-muted">{(latency / 1000).toFixed(1)}s</span>
        ) : null}
      </div>
      {trace?.substitutions?.length ? (
        <p className="text-[10px] text-status-amber">{trace.substitutions.join(" · ")}</p>
      ) : null}
    </div>
  );
}

export function AiTraceExpander({ trace }: { trace?: AITrace | null }) {
  if (!trace) return null;
  const hasChain = trace.chain && trace.chain.length > 0;

  return (
    <details className="rounded-card border border-border-hairline bg-navy-deep/30 p-2 text-[11px]">
      <summary className="cursor-pointer text-text-muted">Model chain details</summary>
      <dl className="mt-2 space-y-1 text-text-secondary">
        {trace.recommendedLabel ? (
          <div>
            <dt className="text-text-muted">Best for this task</dt>
            <dd>
              {trace.recommendedLabel} — {trace.recommendedReason}
            </dd>
          </div>
        ) : null}
        {trace.forcedProvider ? (
          <div>
            <dt className="text-text-muted">Forced provider</dt>
            <dd>{trace.forcedProvider}</dd>
          </div>
        ) : null}
        {hasChain ? (
          <div>
            <dt className="text-text-muted">Provider chain</dt>
            <dd>
              <ul className="list-inside list-disc">
                {trace.chain!.map((c, i) => (
                  <li key={i}>
                    {c.provider}: {c.ok ? "ok" : c.error || "skipped"}
                  </li>
                ))}
              </ul>
            </dd>
          </div>
        ) : null}
      </dl>
    </details>
  );
}
