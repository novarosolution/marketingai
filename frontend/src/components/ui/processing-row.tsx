import { cn } from "@/lib/cn";

export function ProcessingRow({
  busy,
  busyLabel = "Processing…",
  children,
  className,
}: {
  busy?: boolean;
  busyLabel?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn("relative", busy && "pointer-events-none", className)}
      aria-busy={busy || undefined}
    >
      {children}
      {busy && (
        <div
          className="absolute inset-0 z-10 flex items-center justify-center rounded-card bg-navy-deep/50 backdrop-blur-[1px]"
          role="status"
          aria-live="polite"
        >
          <span className="inline-flex items-center gap-2 rounded-full border border-border-hairline bg-navy-base/90 px-3 py-1.5 type-caption text-text-secondary shadow-sm">
            <span
              className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-accent-cyan/40 border-t-accent-cyan motion-reduce:animate-none"
              aria-hidden
            />
            {busyLabel}
          </span>
        </div>
      )}
    </div>
  );
}
