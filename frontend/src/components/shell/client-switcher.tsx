"use client";

import { useClient } from "@/contexts/client-context";
import { cn } from "@/lib/cn";

export function ClientSwitcher({ className }: { className?: string }) {
  const { clients, clientId, setClientId, loading } = useClient();

  if (loading) {
    return (
      <div className={cn("h-9 w-40 animate-pulse rounded-card bg-navy-base", className)} />
    );
  }

  return (
    <select
      value={clientId ?? ""}
      onChange={(e) => setClientId(e.target.value)}
      className={cn(
        "max-w-[200px] truncate rounded-card border border-border-hairline bg-navy-base/60 px-3 py-2 text-sm text-text-primary outline-none focus-visible:border-accent-royal/50 focus-visible:ring-2 focus-visible:ring-accent-cyan sm:max-w-[240px]",
        className
      )}
      aria-label="Select client"
    >
      {clients.map((c) => (
        <option key={c._id} value={c._id}>
          {c.name}
        </option>
      ))}
    </select>
  );
}
