import { cn } from "@/lib/cn";
import type { StatusIconName } from "@/lib/status-system";

const ICONS: Record<StatusIconName, React.ReactNode> = {
  dot: (
    <circle cx="6" cy="6" r="3" stroke="currentColor" strokeWidth="1.5" fill="none" />
  ),
  diamond: (
    <path
      d="M6 1.5 10.5 6 6 10.5 1.5 6 6 1.5z"
      stroke="currentColor"
      strokeWidth="1.2"
      fill="none"
      strokeLinejoin="round"
    />
  ),
  "arrow-up": (
    <path
      d="M6 10V2M6 2 3 5M6 2l3 3"
      stroke="currentColor"
      strokeWidth="1.4"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
    />
  ),
  check: (
    <path
      d="M2.5 6l2.5 2.5L9.5 3.5"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
    />
  ),
  x: (
    <path
      d="M3.5 3.5 8.5 8.5M8.5 3.5 3.5 8.5"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      fill="none"
    />
  ),
  circle: (
    <circle cx="6" cy="6" r="4" stroke="currentColor" strokeWidth="1.5" fill="none" />
  ),
  clock: (
    <>
      <circle cx="6" cy="6" r="4" stroke="currentColor" strokeWidth="1.3" fill="none" />
      <path d="M6 4v2.5l1.5 1.5" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" fill="none" />
    </>
  ),
  alert: (
    <>
      <path d="M6 2.5 10 9.5H2L6 2.5z" stroke="currentColor" strokeWidth="1.2" fill="none" strokeLinejoin="round" />
      <path d="M6 5.5v2" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
      <circle cx="6" cy="9" r="0.6" fill="currentColor" />
    </>
  ),
  send: (
    <path
      d="M2 6.5 10 3 6.5 10 5.5 7 2 6.5z"
      stroke="currentColor"
      strokeWidth="1.2"
      strokeLinejoin="round"
      fill="none"
    />
  ),
  pause: (
    <>
      <rect x="3.5" y="3" width="2" height="6" rx="0.5" fill="currentColor" />
      <rect x="6.5" y="3" width="2" height="6" rx="0.5" fill="currentColor" />
    </>
  ),
  play: <circle cx="6" cy="6" r="3.5" stroke="currentColor" strokeWidth="1.3" fill="none" />,
  draft: (
    <circle
      cx="6"
      cy="6"
      r="4"
      stroke="currentColor"
      strokeWidth="1.3"
      strokeDasharray="2.5 2"
      fill="none"
    />
  ),
};

export function StatusIcon({
  name,
  className,
}: {
  name: StatusIconName;
  className?: string;
}) {
  return (
    <svg
      viewBox="0 0 12 12"
      className={cn("h-3 w-3 shrink-0", className)}
      aria-hidden
    >
      {ICONS[name]}
    </svg>
  );
}
