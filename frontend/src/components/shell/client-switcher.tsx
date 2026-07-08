"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useClient } from "@/contexts/client-context";
import { cn } from "@/lib/cn";
import { NavIcon } from "@/components/shell/nav-icons";

export function ClientSwitcher({ className }: { className?: string }) {
  const { clients, clientId, setClientId, loading, client } = useClient();
  const [open, setOpen] = useState(false);
  const [filter, setFilter] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);

  const filtered = useMemo(() => {
    const q = filter.trim().toLowerCase();
    if (!q) return clients;
    return clients.filter(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        (c.industry ?? "").toLowerCase().includes(q)
    );
  }, [clients, filter]);

  useEffect(() => {
    function onDoc(e: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    if (open) document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, [open]);

  const select = useCallback(
    (id: string) => {
      setClientId(id);
      setOpen(false);
      setFilter("");
    },
    [setClientId]
  );

  if (loading) {
    return (
      <div className={cn("h-11 w-44 animate-pulse rounded-card bg-navy-base", className)} />
    );
  }

  return (
    <div ref={rootRef} className={cn("relative", className)}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className={cn(
          "interactive-subtle flex min-h-[44px] max-w-[220px] items-center gap-2 rounded-card border border-border-hairline bg-navy-base/60 px-3 py-2 text-left text-sm sm:max-w-[260px]",
          "hover:border-accent-royal/35 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan"
        )}
        aria-expanded={open}
        aria-haspopup="listbox"
        aria-label="Switch client"
        data-testid="client-switcher"
      >
        <NavIcon name="clients" className="shrink-0 opacity-80" />
        <span className="min-w-0 flex-1 truncate text-text-primary">
          {client?.name ?? "Select client"}
        </span>
        <NavIcon name="chevron" className={cn("h-3.5 w-3.5 shrink-0 opacity-60", open && "rotate-180")} />
      </button>

      {open && (
        <div
          className="absolute right-0 top-[calc(100%+0.35rem)] z-50 w-72 rounded-card-lg border border-border-hairline bg-navy-base py-2 shadow-3"
          role="listbox"
          data-testid="client-switcher-menu"
        >
          <div className="px-2 pb-2">
            <input
              autoFocus
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              placeholder="Filter clients…"
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-base text-text-primary placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan md:text-sm"
              aria-label="Filter clients"
            />
          </div>
          <ul className="max-h-64 overflow-y-auto">
            {filtered.map((c) => (
              <li key={c._id}>
                <button
                  type="button"
                  role="option"
                  aria-selected={c._id === clientId}
                  className={cn(
                    "flex w-full flex-col items-start px-3 py-2.5 text-left text-sm hover:bg-navy-raised/60",
                    c._id === clientId && "bg-accent-royal/10 text-accent-cyan"
                  )}
                  onClick={() => select(c._id)}
                >
                  <span className="font-medium">{c.name}</span>
                  {c.industry && (
                    <span className="type-caption text-text-muted">{c.industry}</span>
                  )}
                </button>
              </li>
            ))}
            {!filtered.length && (
              <li className="px-3 py-4 text-center type-caption text-text-muted">No clients match</li>
            )}
          </ul>
        </div>
      )}
    </div>
  );
}
