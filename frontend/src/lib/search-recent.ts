/** Recent global search selections — persisted locally. */

const RECENT_KEY = "novaro_search_recent";
const MAX = 8;

export type RecentSearchItem = {
  id: string;
  group: string;
  label: string;
  subtitle?: string;
  href: string;
  ts: number;
};

export function readRecentSearches(): RecentSearchItem[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = localStorage.getItem(RECENT_KEY);
    return raw ? (JSON.parse(raw) as RecentSearchItem[]) : [];
  } catch {
    return [];
  }
}

export function pushRecentSearch(item: Omit<RecentSearchItem, "ts">) {
  if (typeof window === "undefined") return;
  const next: RecentSearchItem[] = [
    { ...item, ts: Date.now() },
    ...readRecentSearches().filter((r) => r.id !== item.id || r.group !== item.group),
  ].slice(0, MAX);
  try {
    localStorage.setItem(RECENT_KEY, JSON.stringify(next));
  } catch {
    /* quota */
  }
}
