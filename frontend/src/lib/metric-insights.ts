import { formatDelta } from "@/lib/format";

export type MetricHighlight = {
  label: string;
  delta: number;
  direction: "up" | "down";
  notable: boolean;
};

const NOTABLE_THRESHOLD = 8;

const METRIC_LABELS: Record<string, string> = {
  roas: "ROAS",
  leads: "Leads",
  revenue: "Revenue",
  spend: "Spend",
  conversionRate: "Conversion rate",
};

/** Pick the most important metric first, then notable changes. */
export function summarizeDeltas(
  deltas: Record<string, number | null | undefined> | undefined,
  priority: string[] = ["revenue", "roas", "leads", "spend", "conversionRate"]
): MetricHighlight[] {
  if (!deltas) return [];
  const highlights: MetricHighlight[] = [];
  for (const key of priority) {
    const delta = deltas[key];
    if (delta === null || delta === undefined) continue;
    highlights.push({
      label: METRIC_LABELS[key] ?? key,
      delta,
      direction: delta >= 0 ? "up" : "down",
      notable: Math.abs(delta) >= NOTABLE_THRESHOLD,
    });
  }
  return highlights.sort((a, b) => {
    if (a.notable !== b.notable) return a.notable ? -1 : 1;
    return Math.abs(b.delta) - Math.abs(a.delta);
  });
}

export function buildDeltaSummary(
  deltas: Record<string, number | null | undefined> | undefined
): string {
  const highlights = summarizeDeltas(deltas).filter((h) => h.notable);
  if (!highlights.length) {
    return "Performance is steady versus the prior period — no major swings detected.";
  }
  const parts = highlights.slice(0, 3).map((h) => {
    const verb = h.direction === "up" ? "up" : "down";
    return `${h.label} ${verb} ${formatDelta(h.delta)}`;
  });
  return `Notable changes: ${parts.join("; ")}.`;
}
