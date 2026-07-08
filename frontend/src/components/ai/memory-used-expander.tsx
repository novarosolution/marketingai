"use client";

import { useState } from "react";
import type { MemoryRecallItem } from "@/lib/types";
import { cn } from "@/lib/cn";

export function MemoryUsedExpander({
  memories,
  className,
}: {
  memories?: MemoryRecallItem[] | null;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  if (!memories?.length) return null;

  return (
    <div
      className={cn("mt-2 rounded-card border border-accent-cyan/20 bg-accent-cyan/5 text-xs", className)}
      data-testid="memory-used-expander"
    >
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between px-3 py-2 text-left text-accent-cyan hover:text-accent-cyan/90"
      >
        <span>Using memory — {memories.length} recalled</span>
        <span aria-hidden>{open ? "▾" : "▸"}</span>
      </button>
      {open && (
        <ul className="border-t border-accent-cyan/15 px-3 py-2 space-y-1.5 text-text-secondary">
          {memories.map((m) => (
            <li key={m._id} className="flex gap-2">
              <span className="shrink-0 rounded px-1.5 py-0.5 text-[9px] uppercase bg-navy-deep/80 text-text-muted">
                {m.scope}
                {m.pinned ? " · pinned" : ""}
              </span>
              <span>{m.content}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
