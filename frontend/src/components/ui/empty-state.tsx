import { cn } from "@/lib/cn";

type EmptyIcon = "inbox" | "chart" | "search" | "folder";

const ICONS: Record<EmptyIcon, React.ReactNode> = {
  inbox: (
    <svg viewBox="0 0 48 48" fill="none" className="h-12 w-12" aria-hidden>
      <rect x="6" y="12" width="36" height="28" rx="4" stroke="currentColor" strokeWidth="1.5" opacity="0.4" />
      <path d="M6 16l18 12 18-12" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.6" />
    </svg>
  ),
  chart: (
    <svg viewBox="0 0 48 48" fill="none" className="h-12 w-12" aria-hidden>
      <path d="M8 38V22M20 38V14M32 38V26M44 38V10" stroke="currentColor" strokeWidth="2" strokeLinecap="round" opacity="0.5" />
      <circle cx="8" cy="22" r="2" fill="currentColor" opacity="0.7" />
      <circle cx="20" cy="14" r="2" fill="currentColor" opacity="0.7" />
      <circle cx="32" cy="26" r="2" fill="currentColor" opacity="0.7" />
      <circle cx="44" cy="10" r="2" fill="currentColor" opacity="0.7" />
    </svg>
  ),
  search: (
    <svg viewBox="0 0 48 48" fill="none" className="h-12 w-12" aria-hidden>
      <circle cx="22" cy="22" r="12" stroke="currentColor" strokeWidth="1.5" opacity="0.5" />
      <path d="M31 31l10 10" stroke="currentColor" strokeWidth="2" strokeLinecap="round" opacity="0.6" />
    </svg>
  ),
  folder: (
    <svg viewBox="0 0 48 48" fill="none" className="h-12 w-12" aria-hidden>
      <path d="M6 14h12l4 4h20v22H6V14z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" opacity="0.5" />
    </svg>
  ),
};

export function EmptyState({
  title,
  description,
  action,
  icon = "inbox",
  className,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
  icon?: EmptyIcon;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-card-lg border border-dashed border-border-hairline bg-navy-base/30 px-6 py-14 text-center",
        className
      )}
    >
      <div className="mb-4 text-accent-cyan/60">{ICONS[icon]}</div>
      <p className="font-heading text-lg font-semibold text-text-primary">{title}</p>
      <p className="mt-2 max-w-md text-sm text-text-muted">{description}</p>
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}
