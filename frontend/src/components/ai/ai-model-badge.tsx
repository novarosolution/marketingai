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
  brain: "Answered by Novaro Brain",
  "novaro-only": "Answered by Novaro AI",
  "novaro-only-self": "Answered by Novaro AI",
  "draft+finalize": "Free draft → Premium finalize",
  "free-only": "Free only",
  "claude-only": "Premium only",
  forced: "Forced model",
  compare: "Multi-AI compare",
  merged: "Merged result",
};

export function AiModelBadge({ trace, modelProvider, model, className }: Props) {
  const mode = trace?.mode || "unknown";
  const isBrain = mode === "brain" || mode === "novaro-only" || mode === "novaro-only-self" || trace?.novaroOnly;
  const draft = trace?.draftProvider;
  const finalP = trace?.finalProvider || modelProvider;
  const finalM = trace?.finalModel || model;
  const latency = trace?.latencyMs;
  const confidence = trace?.brainConfidence;

  return (
    <div className={cn("flex flex-wrap items-center gap-1.5", className)} data-testid="ai-model-badge">
      <span
        className={cn(
          "rounded-full px-2 py-0.5 type-micro font-medium",
          isBrain
            ? "bg-status-green/15 text-status-green"
            : "bg-accent-royal/12 text-accent-cyan"
        )}
      >
        {MODE_LABELS[mode] || mode}
      </span>
      {finalP && !isBrain && mode !== "draft+finalize" ? (
        <span className="type-micro text-text-muted">
          {finalP}
          {finalM ? ` · ${finalM}` : ""}
          {latency != null && latency > 0 ? ` · ${(latency / 1000).toFixed(1)}s` : ""}
        </span>
      ) : null}
      {isBrain && confidence != null ? (
        <span className="type-micro text-text-muted">{(confidence * 100).toFixed(0)}%</span>
      ) : mode === "draft+finalize" && draft && finalP ? (
        <span className="type-micro text-text-muted">
          {draft} → {finalP}
        </span>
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
        {trace.brainConfidence != null ? (
          <div>
            <dt className="text-text-muted">Brain confidence</dt>
            <dd>{(trace.brainConfidence * 100).toFixed(1)}%</dd>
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
