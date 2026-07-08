"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/cn";
import { dismissTour, isTourDismissed, skipAllOnboarding } from "@/lib/onboarding";
import { Btn } from "@/components/ui/btn";

export function ModuleOnboarding({
  moduleId,
  title,
  tips,
  className,
}: {
  moduleId: string;
  title: string;
  tips: { title: string; body: string }[];
  className?: string;
}) {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    setVisible(!isTourDismissed(moduleId));
  }, [moduleId]);

  if (!visible || tips.length === 0) return null;

  return (
    <div
      className={cn(
        "rounded-card-lg border border-accent-royal/25 bg-gradient-to-br from-accent-royal/10 via-navy-base/40 to-navy-deep/30 p-5 shadow-panel",
        className
      )}
      data-testid="module-onboarding"
      role="region"
      aria-label={`${title} onboarding`}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="type-eyebrow text-accent-cyan">Quick start</p>
          <h2 className="type-h3 mt-1 text-text-primary">{title}</h2>
        </div>
        <button
          type="button"
          onClick={() => {
            dismissTour(moduleId);
            setVisible(false);
          }}
          className="interactive-subtle shrink-0 rounded-xs p-1.5 type-caption text-text-muted hover:text-text-primary"
          aria-label="Dismiss onboarding"
        >
          ✕
        </button>
      </div>

      <ol className="mt-4 space-y-3">
        {tips.map((tip, i) => (
          <li key={tip.title} className="flex gap-3">
            <span
              className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent-royal/20 type-caption font-semibold text-accent-cyan"
              aria-hidden
            >
              {i + 1}
            </span>
            <div>
              <p className="type-label text-text-primary">{tip.title}</p>
              <p className="mt-0.5 type-caption text-text-muted">{tip.body}</p>
            </div>
          </li>
        ))}
      </ol>

      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-divider/60 pt-4">
        <Btn
          variant="ghost"
          size="sm"
          onClick={() => {
            dismissTour(moduleId);
            setVisible(false);
          }}
        >
          Got it, hide this
        </Btn>
        <button
          type="button"
          onClick={() => {
            skipAllOnboarding();
            setVisible(false);
          }}
          className="type-caption text-text-muted underline-offset-2 hover:text-text-secondary hover:underline"
        >
          Skip all tips
        </button>
      </div>
    </div>
  );
}
