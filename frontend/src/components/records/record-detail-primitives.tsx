"use client";

import { cn } from "@/lib/cn";
import Link from "next/link";

/** Compact link row for related records in detail drawers. */
export function RelatedRecordLink({
  href,
  label,
  meta,
  icon = "→",
}: {
  href: string;
  label: string;
  meta?: string;
  icon?: string;
}) {
  return (
    <Link
      href={href}
      className="interactive flex items-center gap-3 rounded-card border border-border-hairline bg-navy-deep/30 px-3 py-2.5 hover:border-accent-royal/30 hover:bg-navy-deep/50"
    >
      <span
        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-card bg-accent-royal/10 text-sm text-accent-cyan"
        aria-hidden
      >
        {icon}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate type-body font-medium text-text-primary">{label}</span>
        {meta && <span className="block truncate type-caption text-text-muted">{meta}</span>}
      </span>
      <span className="shrink-0 text-text-muted" aria-hidden>
        ›
      </span>
    </Link>
  );
}

/** Key-value grid for overview tabs. */
export function DetailFieldGrid({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("grid grid-cols-1 gap-3 sm:grid-cols-2", className)}>{children}</div>
  );
}

export function DetailSection({
  title,
  children,
  className,
}: {
  title: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("space-y-2", className)}>
      <h3 className="type-label text-text-muted">{title}</h3>
      {children}
    </section>
  );
}

/** AI safety note shown on AI tabs — approval safety preserved. */
export function AiSafetyNote() {
  return (
    <p className="mb-3 rounded-card border border-accent-cyan/20 bg-accent-cyan/5 px-3 py-2 type-caption text-text-muted">
      Suggestions only — nothing is sent, spent, or approved automatically. You choose whether to act.
    </p>
  );
}

export type RecordDetailTab = "overview" | "activity" | "ai" | "related";

export const RECORD_DETAIL_TABS: { id: RecordDetailTab; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "activity", label: "Activity" },
  { id: "ai", label: "AI" },
  { id: "related", label: "Related" },
];
