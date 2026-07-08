"use client";

import { cn } from "@/lib/cn";
import type { AITrace } from "@/lib/types";

export function BrainSources({ trace, className }: { trace?: AITrace | null; className?: string }) {
  const sources = trace?.brainSources?.filter((s) => s.title) ?? [];
  if (!sources.length) return null;

  const isBrain = trace?.mode === "brain" || trace?.finalProvider === "novaro_brain";

  return (
    <div className={cn("rounded-card border border-accent-cyan/25 bg-accent-cyan/5 p-2 type-caption", className)} data-testid="brain-sources">
      <p className="type-label text-accent-cyan mb-1">
        {isBrain ? "Answered by Novaro Brain" : "Sources"}
        {trace?.brainConfidence != null && (
          <span className="ml-2 text-text-muted font-normal">
            ({Math.round(trace.brainConfidence * 100)}% match est.)
          </span>
        )}
      </p>
      <ul className="space-y-1">
        {sources.slice(0, 6).map((s, i) => (
          <li key={`${s.entryId ?? s.title}-${i}`}>
            {s.url ? (
              <a href={s.url} target="_blank" rel="noopener noreferrer" className="text-accent-cyan hover:underline">
                {s.title}
              </a>
            ) : (
              <span className="text-text-secondary">{s.title}</span>
            )}
            {s.type && s.type !== "document" && (
              <span className="ml-1 text-text-muted">({s.type})</span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
