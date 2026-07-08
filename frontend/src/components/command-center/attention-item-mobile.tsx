"use client";

import { useMotionValue, useTransform, motion, PanInfo } from "framer-motion";
import Link from "next/link";
import { Btn } from "@/components/ui/btn";
import { Badge } from "@/components/ui/badge";
import { Panel } from "@/components/ui/panel";
import type { AttentionItem } from "@/lib/types";
import { cn } from "@/lib/cn";

const KIND_ICONS: Record<string, string> = {
  proposal: "✨",
  deal_risk: "⚠️",
  invoice: "🧾",
  message: "💬",
  appointment: "📅",
  task: "✓",
  review: "⭐",
  opportunity: "📈",
};

export function AttentionItemMobile({
  item,
  onApprove,
  onSnooze,
  onDismiss,
  onDraft,
  pending,
}: {
  item: AttentionItem;
  onApprove?: () => void;
  onSnooze?: () => void;
  onDismiss?: () => void;
  onDraft?: () => void;
  pending?: boolean;
}) {
  const x = useMotionValue(0);
  const bgApprove = useTransform(x, [0, 80], ["rgba(0,180,100,0)", "rgba(0,180,100,0.35)"]);
  const bgSnooze = useTransform(x, [-80, 0], ["rgba(255,180,0,0.35)", "rgba(255,180,0,0)"]);

  const onDragEnd = (_: unknown, info: PanInfo) => {
    if (info.offset.x > 80 && onApprove) onApprove();
    else if (info.offset.x < -80 && onSnooze) onSnooze();
  };

  return (
    <div className="relative overflow-hidden rounded-card" data-testid="attention-item-mobile">
      <motion.div className="pointer-events-none absolute inset-0 flex items-center justify-between px-4" style={{ background: bgApprove }}>
        <span className="text-xs font-medium text-status-green">Approve →</span>
      </motion.div>
      <motion.div className="pointer-events-none absolute inset-0 flex items-center justify-end px-4" style={{ background: bgSnooze }}>
        <span className="text-xs font-medium text-status-amber">← Snooze</span>
      </motion.div>
      <motion.div
        style={{ x }}
        drag="x"
        dragConstraints={{ left: 0, right: 0 }}
        dragElastic={0.15}
        onDragEnd={onDragEnd}
        className="relative touch-pan-y"
      >
        <Panel className="flex flex-col gap-2 p-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0 flex-1">
            <div className="mb-0.5 flex items-center gap-2">
              <span>{KIND_ICONS[item.kind] ?? "•"}</span>
              <span className="text-[10px] uppercase text-text-muted">{item.clientName}</span>
              <Badge className="text-[9px]">{item.kind.replace("_", " ")}</Badge>
            </div>
            <p className="truncate text-sm font-medium">{item.title}</p>
            <p className="truncate text-xs text-text-muted">{item.reason}</p>
          </div>
          <div className="flex shrink-0 gap-1">
            {item.actionType === "approve" && item.proposalId && onApprove ? (
              <Btn variant="primary" className="min-h-[44px] text-xs" disabled={pending} onClick={onApprove}>
                {item.actionLabel}
              </Btn>
            ) : item.actionType === "draft_action" && item.opportunityId && onDraft ? (
              <Btn variant="primary" className="min-h-[44px] text-xs" disabled={pending} onClick={onDraft}>
                {item.actionLabel}
              </Btn>
            ) : (
              <Link href={item.actionHref || "/"}>
                <Btn variant="ghost" className={cn("min-h-[44px] text-xs")}>{item.actionLabel}</Btn>
              </Link>
            )}
            {onDismiss && (
              <Btn variant="ghost" className="min-h-[44px] text-xs text-text-muted" onClick={onDismiss}>
                ✕
              </Btn>
            )}
          </div>
        </Panel>
      </motion.div>
    </div>
  );
}
