import { cn } from "@/lib/cn";

export function ProgressIndicator({
  value,
  label,
  showPercent = true,
  size = "md",
  className,
  "aria-label": ariaLabel,
}: {
  value: number;
  label?: string;
  showPercent?: boolean;
  size?: "sm" | "md";
  className?: string;
  "aria-label"?: string;
}) {
  const pct = Math.min(100, Math.max(0, Math.round(value)));

  return (
    <div className={cn("w-full", className)}>
      {(label || showPercent) && (
        <div className="mb-1.5 flex items-center justify-between gap-2 type-caption text-text-muted">
          {label && <span className="text-text-secondary">{label}</span>}
          {showPercent && <span className="tabular-nums">{pct}%</span>}
        </div>
      )}
      <div
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={ariaLabel ?? label ?? "Progress"}
        className={cn(
          "overflow-hidden rounded-full bg-navy-deep/60 ring-1 ring-border-hairline/60",
          size === "sm" ? "h-1.5" : "h-2"
        )}
      >
        <div
          className={cn(
            "h-full rounded-full bg-accent-cyan transition-all duration-normal",
            pct >= 100 && "bg-status-green"
          )}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export function StepProgress({
  steps,
  className,
}: {
  steps: { id: string; label: string; done: boolean }[];
  className?: string;
}) {
  const doneCount = steps.filter((s) => s.done).length;

  return (
    <div className={cn("space-y-3", className)}>
      <ProgressIndicator
        value={(doneCount / Math.max(steps.length, 1)) * 100}
        label={`${doneCount} of ${steps.length} complete`}
        aria-label={`Setup progress, ${doneCount} of ${steps.length} steps complete`}
      />
      <ol className="flex flex-wrap gap-2">
        {steps.map((step, i) => (
          <li
            key={step.id}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 type-micro",
              step.done
                ? "border-status-green/30 bg-status-green/10 text-status-green"
                : "border-border-hairline bg-navy-base/40 text-text-muted"
            )}
          >
            <span aria-hidden className="tabular-nums">{i + 1}</span>
            <span>{step.label}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
