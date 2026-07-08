import { cn } from "@/lib/cn";

export type EmptyIcon =
  | "inbox"
  | "chart"
  | "search"
  | "folder"
  | "users"
  | "pipeline"
  | "calendar"
  | "brain"
  | "spark"
  | "check"
  | "megaphone"
  | "form"
  | "mail"
  | "workflow"
  | "tasks"
  | "social"
  | "plug"
  | "funnel"
  | "star";

const ICONS: Record<EmptyIcon, React.ReactNode> = {
  inbox: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <rect x="6" y="12" width="36" height="28" rx="4" stroke="currentColor" strokeWidth="1.5" opacity="0.35" />
      <path d="M6 16l18 12 18-12" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.5" />
    </svg>
  ),
  chart: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <path d="M8 38V22M20 38V14M32 38V26M44 38V10" stroke="currentColor" strokeWidth="2" strokeLinecap="round" opacity="0.45" />
    </svg>
  ),
  search: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <circle cx="22" cy="22" r="12" stroke="currentColor" strokeWidth="1.5" opacity="0.45" />
      <path d="M31 31l10 10" stroke="currentColor" strokeWidth="2" strokeLinecap="round" opacity="0.55" />
    </svg>
  ),
  folder: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <path d="M6 14h12l4 4h20v22H6V14z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" opacity="0.45" />
    </svg>
  ),
  users: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <circle cx="18" cy="16" r="6" stroke="currentColor" strokeWidth="1.5" opacity="0.5" />
      <path d="M8 38c0-6 4.5-10 10-10s10 4 10 10" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.45" />
      <circle cx="34" cy="18" r="4" stroke="currentColor" strokeWidth="1.2" opacity="0.35" />
      <path d="M28 38c0-4 2.5-7 6-7" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" opacity="0.3" />
    </svg>
  ),
  pipeline: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <rect x="6" y="10" width="10" height="28" rx="2" stroke="currentColor" strokeWidth="1.5" opacity="0.4" />
      <rect x="19" y="10" width="10" height="28" rx="2" stroke="currentColor" strokeWidth="1.5" opacity="0.55" />
      <rect x="32" y="10" width="10" height="28" rx="2" stroke="currentColor" strokeWidth="1.5" opacity="0.7" />
    </svg>
  ),
  calendar: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <rect x="8" y="10" width="32" height="30" rx="3" stroke="currentColor" strokeWidth="1.5" opacity="0.4" />
      <path d="M8 18h32M16 6v8M32 6v8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.5" />
      <rect x="14" y="24" width="6" height="6" rx="1" fill="currentColor" opacity="0.25" />
      <rect x="28" y="24" width="6" height="6" rx="1" fill="currentColor" opacity="0.35" />
    </svg>
  ),
  brain: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <path d="M24 8c-6 0-10 4-10 10 0 3 1 5 2 7-3 2-4 5-4 8 0 5 4 9 9 9h6c5 0 9-4 9-9 0-3-1-6-4-8 1-2 2-4 2-7 0-6-4-10-10-10z" stroke="currentColor" strokeWidth="1.5" opacity="0.45" />
    </svg>
  ),
  spark: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <path d="M24 6l2 10 10 2-10 2-2 10-2-10-10-2 10-2 2-10z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" opacity="0.55" />
    </svg>
  ),
  check: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <circle cx="24" cy="24" r="16" stroke="currentColor" strokeWidth="1.5" opacity="0.35" />
      <path d="M16 24l6 6 12-14" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" opacity="0.6" />
    </svg>
  ),
  megaphone: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <path d="M8 20h8l12-8v24l-12-8H8V20z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" opacity="0.5" />
      <path d="M32 16v16" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.35" />
    </svg>
  ),
  form: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <rect x="10" y="8" width="28" height="32" rx="3" stroke="currentColor" strokeWidth="1.5" opacity="0.4" />
      <path d="M16 18h16M16 26h16M16 34h10" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.45" />
    </svg>
  ),
  mail: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <rect x="6" y="12" width="36" height="24" rx="3" stroke="currentColor" strokeWidth="1.5" opacity="0.4" />
      <path d="M6 16l18 14 18-14" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" opacity="0.5" />
    </svg>
  ),
  workflow: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <rect x="6" y="18" width="12" height="12" rx="2" stroke="currentColor" strokeWidth="1.5" opacity="0.45" />
      <rect x="30" y="8" width="12" height="12" rx="2" stroke="currentColor" strokeWidth="1.5" opacity="0.45" />
      <rect x="30" y="28" width="12" height="12" rx="2" stroke="currentColor" strokeWidth="1.5" opacity="0.45" />
      <path d="M18 24h8M26 24l4-8M26 24l4 8" stroke="currentColor" strokeWidth="1.2" opacity="0.4" />
    </svg>
  ),
  tasks: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <rect x="10" y="8" width="28" height="32" rx="3" stroke="currentColor" strokeWidth="1.5" opacity="0.35" />
      <path d="M16 18l4 4 8-8M16 30h16" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.5" />
    </svg>
  ),
  social: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <circle cx="24" cy="24" r="14" stroke="currentColor" strokeWidth="1.5" opacity="0.35" />
      <circle cx="18" cy="22" r="2" fill="currentColor" opacity="0.4" />
      <circle cx="30" cy="22" r="2" fill="currentColor" opacity="0.4" />
      <path d="M18 30c2 2 10 2 12 0" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.45" />
    </svg>
  ),
  plug: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <path d="M16 16v-6M32 16v-6M14 16h20v8c0 6-4 10-10 10s-10-4-10-10v-8z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" opacity="0.45" />
      <path d="M24 34v8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.4" />
    </svg>
  ),
  funnel: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <path d="M10 10h28L28 24v14H20V24L10 10z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" opacity="0.45" />
    </svg>
  ),
  star: (
    <svg viewBox="0 0 48 48" fill="none" className="h-11 w-11" aria-hidden>
      <path d="M24 8l4 12h12l-10 8 4 12-10-7-10 7 4-12-10-8h12l4-12z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" opacity="0.45" />
    </svg>
  ),
};

export function EmptyState({
  title,
  whatIs,
  description,
  action,
  icon = "inbox",
  className,
  "data-testid": testId,
}: {
  title: string;
  whatIs?: string;
  description: string;
  action?: React.ReactNode;
  icon?: EmptyIcon;
  className?: string;
  "data-testid"?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-card-lg border border-dashed border-border-hairline bg-navy-base/25 px-6 py-12 text-center",
        className
      )}
      data-testid={testId ?? "empty-state"}
    >
      <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-gradient-to-br from-accent-royal/15 to-accent-cyan/10 text-accent-cyan/80 ring-1 ring-accent-royal/20">
        {ICONS[icon]}
      </div>
      <p className="type-h3 text-text-primary">{title}</p>
      {whatIs && (
        <p className="mt-2 max-w-md type-body font-medium text-text-secondary">{whatIs}</p>
      )}
      <p className={cn("max-w-md type-body text-text-muted", whatIs ? "mt-1.5" : "mt-2")}>
        {description}
      </p>
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}
