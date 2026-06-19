"use client";

import { useState } from "react";
import type { ContextUsedSummary } from "@/lib/types";
import { cn } from "@/lib/cn";

function hasFacts(ctx: ContextUsedSummary): boolean {
  return !!(
    ctx.brandName ||
    ctx.oneLiner ||
    ctx.tone ||
    ctx.offerings?.length ||
    ctx.usps?.length ||
    ctx.personas?.length ||
    ctx.goals?.length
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
        <span>Context used — {contextUsed.brandName || "client profile"}</span>
        <span aria-hidden>{open ? "▾" : "▸"}</span>
      </button>
      {open && (
        <div className="border-t border-border-hairline/60 px-3 py-2 space-y-2 text-text-secondary">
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
