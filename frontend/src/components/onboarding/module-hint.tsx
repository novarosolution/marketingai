"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/cn";
import { dismissHint, isHintDismissed } from "@/lib/onboarding";

export function ModuleHint({
  moduleId,
  text,
  className,
}: {
  moduleId: string;
  text: string;
  className?: string;
}) {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    setVisible(!isHintDismissed(moduleId));
  }, [moduleId]);

  if (!visible) return null;

  return (
    <div
      className={cn(
        "flex items-center gap-2 rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2",
        className
      )}
      data-testid="module-hint"
      role="note"
    >
      <p className="min-w-0 flex-1 type-caption text-text-muted">{text}</p>
      <button
        type="button"
        onClick={() => {
          dismissHint(moduleId);
          setVisible(false);
        }}
        className="interactive-subtle shrink-0 rounded-xs px-2 py-1 type-caption text-text-muted hover:text-text-primary"
        aria-label="Dismiss hint"
      >
        Got it
      </button>
    </div>
  );
}
