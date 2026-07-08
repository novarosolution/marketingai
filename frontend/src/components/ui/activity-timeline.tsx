"use client";

import { motion } from "framer-motion";
import { formatShortDate } from "@/lib/format";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";
import { PanelSkeleton } from "@/components/ui/skeleton";

export type TimelineItem = {
  id: string;
  type: string;
  at: string;
  body: string;
  by?: string;
  icon?: string;
};

const DEFAULT_ICONS: Record<string, string> = {
  note: "📝",
  call: "📞",
  email: "✉️",
  whatsapp: "💬",
  meeting: "📅",
  status: "🔄",
  comment: "💬",
  audit: "📋",
};

export function ActivityTimeline({
  items,
  loading,
  emptyMessage = "No activity yet.",
}: {
  items: TimelineItem[];
  loading?: boolean;
  emptyMessage?: string;
}) {
  const reduced = usePrefersReducedMotion();

  if (loading) return <PanelSkeleton rows={4} />;

  if (items.length === 0) {
    return (
      <p className="py-6 text-center text-sm text-text-muted">{emptyMessage}</p>
    );
  }

  return (
    <ol className="space-y-0" aria-label="Activity timeline">
      {items.map((item, i) => (
        <motion.li
          key={item.id}
          initial={reduced ? false : { opacity: 0, x: 8 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: reduced ? 0 : i * 0.04 }}
          className="relative border-l-2 border-border-hairline pl-4 pb-4 last:pb-0"
        >
          <div className="absolute -left-[5px] top-1 h-2 w-2 rounded-full bg-accent-royal" />
          <div className="flex flex-wrap items-center gap-2 text-xs text-text-muted">
            <span aria-hidden>{item.icon ?? DEFAULT_ICONS[item.type] ?? "•"}</span>
            <span className="uppercase">{item.type}</span>
            <span aria-hidden>·</span>
            <time dateTime={item.at}>{formatShortDate(item.at)}</time>
            {item.by && (
              <>
                <span aria-hidden>·</span>
                <span>{item.by}</span>
              </>
            )}
          </div>
          <p className="mt-1 text-sm leading-relaxed text-text-secondary">{item.body}</p>
        </motion.li>
      ))}
    </ol>
  );
}
