"use client";

import { cn } from "@/lib/cn";
import type { DraftStatus } from "@/hooks/use-form-draft";

export function FormSection({
  title,
  description,
  children,
  className,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("space-y-4", className)}>
      <div>
        <h3 className="type-label text-text-primary">{title}</h3>
        {description && (
          <p className="mt-0.5 type-caption text-text-muted">{description}</p>
        )}
      </div>
      {children}
    </section>
  );
}

export function FormGrid({
  children,
  cols = 2,
  className,
}: {
  children: React.ReactNode;
  cols?: 1 | 2 | 3;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "grid gap-4",
        cols === 1 && "grid-cols-1",
        cols === 2 && "grid-cols-1 sm:grid-cols-2",
        cols === 3 && "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3",
        className
      )}
    >
      {children}
    </div>
  );
}

export function FormActions({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col-reverse gap-2 border-t border-divider pt-4 sm:flex-row sm:justify-end",
        className
      )}
    >
      {children}
    </div>
  );
}

export function FormSaveStatus({ status }: { status: DraftStatus }) {
  if (status === "idle") return null;
  return (
    <p
      className={cn(
        "type-caption transition-opacity",
        status === "saving" ? "text-text-muted" : "text-status-green"
      )}
      aria-live="polite"
      data-testid="form-save-status"
    >
      {status === "saving" ? "Saving draft…" : "Draft saved"}
    </p>
  );
}

type WizardStep = { id: string; label: string };

export function WizardProgress({
  steps,
  currentId,
  className,
}: {
  steps: readonly WizardStep[];
  currentId: string;
  className?: string;
}) {
  const currentIndex = steps.findIndex((s) => s.id === currentId);

  return (
    <div className={cn("space-y-3", className)} data-testid="wizard-progress">
      <div className="flex items-center justify-between type-caption text-text-muted">
        <span>
          Step {currentIndex + 1} of {steps.length}
        </span>
        <span>{steps[currentIndex]?.label}</span>
      </div>
      <div
        className="h-1.5 overflow-hidden rounded-full bg-navy-deep/80"
        role="progressbar"
        aria-valuenow={currentIndex + 1}
        aria-valuemin={1}
        aria-valuemax={steps.length}
      >
        <div
          className="h-full rounded-full bg-gradient-to-r from-accent-cyan to-accent-royal transition-all duration-300"
          style={{ width: `${((currentIndex + 1) / steps.length) * 100}%` }}
        />
      </div>
      <ol className="flex flex-wrap gap-2">
        {steps.map((step, i) => {
          const done = i < currentIndex;
          const active = step.id === currentId;
          return (
            <li
              key={step.id}
              className={cn(
                "rounded-full px-2.5 py-1 type-micro border",
                active && "border-accent-cyan/40 bg-accent-cyan/10 text-accent-cyan",
                done && !active && "border-status-green/30 text-status-green",
                !done && !active && "border-border-hairline text-text-muted"
              )}
            >
              {done && !active ? "✓ " : ""}
              {step.label}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
