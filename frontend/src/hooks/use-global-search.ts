"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { allNavItems } from "@/lib/nav";
import { QUICK_ACTIONS } from "@/lib/quick-actions";

export type SearchResultItem = {
  id: string;
  label: string;
  subtitle?: string;
  href: string;
  meta?: Record<string, string>;
};

export type SearchResultGroup = {
  id: string;
  label: string;
  items: SearchResultItem[];
};

type GlobalSearchResponse = {
  query: string;
  groups: SearchResultGroup[];
};

export function filterPages(query: string): SearchResultItem[] {
  const q = query.trim().toLowerCase();
  const items = allNavItems();
  if (!q) return items.slice(0, 6).map((n) => ({ id: n.href, label: n.label, href: n.href }));
  return items
    .filter((n) => n.label.toLowerCase().includes(q) || n.href.toLowerCase().includes(q.replace(/\s+/g, "")))
    .map((n) => ({ id: n.href, label: n.label, href: n.href }));
}

export function filterQuickActions(query: string): SearchResultItem[] {
  const q = query.trim().toLowerCase();
  return QUICK_ACTIONS.filter(
    (a) =>
      !q ||
      a.label.toLowerCase().includes(q) ||
      a.hint.toLowerCase().includes(q) ||
      a.keywords?.some((k) => k.includes(q))
  ).map((a) => ({
    id: `action-${a.id}`,
    label: a.label,
    subtitle: a.hint,
    href: a.href,
    meta: { action: a.id, requiresClient: a.requiresClient ? "1" : "0" },
  }));
}

export function useGlobalSearch(query: string, enabled: boolean) {
  const { clientId } = useClient();
  const q = query.trim();

  return useQuery({
    queryKey: ["global-search", clientId, q],
    queryFn: async () => {
      const { data } = await api.get<GlobalSearchResponse>("/search", {
        params: { q, clientId, limit: 5 },
      });
      return data.groups;
    },
    enabled: enabled && q.length >= 2,
    staleTime: 30_000,
  });
}
