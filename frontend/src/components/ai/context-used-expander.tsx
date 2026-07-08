"use client";

import { useState } from "react";
import type { ContextRetrievalItem, ContextUsedSummary } from "@/lib/types";
import { cn } from "@/lib/cn";

function hasFacts(ctx: ContextUsedSummary): boolean {
  return !!(
    ctx.brandName ||
    ctx.oneLiner ||
    ctx.tone ||
    ctx.offerings?.length ||
    ctx.usps?.length ||
    ctx.personas?.length ||
    ctx.goals?.length ||
    ctx.retrievalItems?.length ||
    ctx.recentActivity?.length
  );
}

function kindLabel(kind: string | undefined): string {
  switch (kind) {
    case "brain":
      return "Brain";
    case "memory":
      return "Memory";
    case "activity":
      return "Activity";
    case "metrics":
      return "Metrics";
    default:
      return "Source";
  }
}

function RetrievalList({ items }: { items: ContextRetrievalItem[] }) {
  return (
    <ul className="space-y-2">
      {items.map((item, i) => (
        <li key={item.sourceId ?? `${item.kind}-${i}`} className="rounded-md bg-surface-elevated/40 px-2 py-1.5">
          <div className="flex items-center justify-between gap-2">
            <span className="font-medium text-text-secondary">{item.title || "Untitled"}</span>
            <span className="shrink-0 text-[10px] uppercase tracking-wide text-text-muted">
              {kindLabel(item.kind)}
              {item.relevance != null ? ` · ${Math.round(item.relevance * 100)}%` : ""}
            </span>
          </div>
          {item.snippet ? <p className="mt-1 line-clamp-3 text-text-muted">{item.snippet}</p> : null}
        </li>
      ))}
    </ul>
  );
}

export function ContextUsedExpander({
  contextUsed,
  className,
}: {
  contextUsed?: ContextUsedSummary | null;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  if (!contextUsed || !hasFacts(contextUsed)) return null;

  const retrieval = contextUsed.retrievalItems ?? [];
  const hasProfile = !!(
    contextUsed.brandName ||
    contextUsed.oneLiner ||
    contextUsed.tone ||
    contextUsed.offerings?.length
  );

  return (
    <div
      className={cn("mt-2 rounded-card border border-border-hairline/80 text-xs", className)}
      data-testid="context-used-expander"
    >
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between px-3 py-2 text-left text-text-muted hover:text-text-secondary"
      >
        <span>
          Context used
          {contextUsed.brandName ? ` — ${contextUsed.brandName}` : ""}
          {retrieval.length ? ` (${retrieval.length} sources)` : ""}
        </span>
        <span aria-hidden>{open ? "▾" : "▸"}</span>
      </button>
      {open && (
        <div className="border-t border-border-hairline/60 px-3 py-2 space-y-3 text-text-secondary">
          {hasProfile && (
            <div className="space-y-2">
              <p className="text-[10px] uppercase tracking-wide text-text-muted">Client profile</p>
              {contextUsed.oneLiner && (
                <p>
                  <span className="text-text-muted">Pitch: </span>
                  {contextUsed.oneLiner}
                </p>
              )}
              {contextUsed.tone && (
                <p>
                  <span className="text-text-muted">Tone: </span>
                  {contextUsed.tone}
                </p>
              )}
              {contextUsed.offerings?.length ? (
                <p>
                  <span className="text-text-muted">Services: </span>
                  {contextUsed.offerings.join(", ")}
                </p>
              ) : null}
              {contextUsed.usps?.length ? (
                <p>
                  <span className="text-text-muted">USPs: </span>
                  {contextUsed.usps.join("; ")}
                </p>
              ) : null}
              {contextUsed.personas?.length ? (
                <p>
                  <span className="text-text-muted">Audience: </span>
                  {contextUsed.personas.join("; ")}
                </p>
              ) : null}
              {contextUsed.doSay?.length ? (
                <p>
                  <span className="text-text-muted">Do say: </span>
                  {contextUsed.doSay.join(", ")}
                </p>
              ) : null}
              {contextUsed.dontSay?.length ? (
                <p>
                  <span className="text-text-muted">Don&apos;t say: </span>
                  {contextUsed.dontSay.join(", ")}
                </p>
              ) : null}
              {contextUsed.goals?.length ? (
                <p>
                  <span className="text-text-muted">Goals: </span>
                  {contextUsed.goals.join("; ")}
                </p>
              ) : null}
              {contextUsed.priorityChannels?.length ? (
                <p>
                  <span className="text-text-muted">Channels: </span>
                  {contextUsed.priorityChannels.join(", ")}
                </p>
              ) : null}
            </div>
          )}

          {retrieval.length > 0 && (
            <div>
              <p className="text-[10px] uppercase tracking-wide text-text-muted mb-2">
                Retrieved for this answer
              </p>
              <RetrievalList items={retrieval} />
            </div>
          )}

          {contextUsed.recentActivity?.length ? (
            <div>
              <p className="text-[10px] uppercase tracking-wide text-text-muted mb-1">Recent activity</p>
              <ul className="list-disc pl-4 space-y-1 text-text-muted">
                {contextUsed.recentActivity.map((line, i) => (
                  <li key={i} className="line-clamp-2">
                    {line}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {contextUsed.assetDescriptions?.length ? (
            <div>
              <p className="text-text-muted mb-1">Visual assets:</p>
              <ul className="list-disc pl-4 space-y-1">
                {contextUsed.assetDescriptions.map((d, i) => (
                  <li key={i} className="line-clamp-2">
                    {d}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
