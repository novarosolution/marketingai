"use client";

import { useCallback, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { cn } from "@/lib/cn";
import { motionPresets, motionTransition } from "@/lib/motion-presets";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";
import { MOTION } from "@/lib/tokens";

type CopyFeedbackProps = {
  text: string;
  className?: string;
  label?: string;
  copiedLabel?: string;
  onCopied?: () => void;
};

/** Copy control with subtle check feedback — respects reduced motion. */
export function CopyFeedback({
  text,
  className,
  label = "Copy",
  copiedLabel = "Copied",
  onCopied,
}: CopyFeedbackProps) {
  const reduced = usePrefersReducedMotion();
  const [copied, setCopied] = useState(false);

  const copy = useCallback(async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      onCopied?.();
      setTimeout(() => setCopied(false), 1400);
    } catch {
      /* clipboard denied */
    }
  }, [text, onCopied]);

  const pop = motionPresets.successPop(reduced);

  return (
    <button
      type="button"
      onClick={copy}
      className={cn(
        "interactive-subtle inline-flex min-w-[3.5rem] items-center justify-center gap-1 rounded-sm px-1.5 py-0.5 type-caption",
        copied ? "text-status-green" : "text-accent-cyan hover:text-accent-cyan/90",
        className
      )}
      aria-live="polite"
    >
      <AnimatePresence mode="wait" initial={false}>
        {copied ? (
          <motion.span
            key="copied"
            className="inline-flex items-center gap-1"
            initial={pop.initial}
            animate={pop.animate}
            exit={{ opacity: 0 }}
            transition={motionTransition(reduced, MOTION.fast)}
          >
            <span aria-hidden>✓</span>
            {copiedLabel}
          </motion.span>
        ) : (
          <motion.span
            key="copy"
            initial={{ opacity: 1 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={motionTransition(reduced, MOTION.instant)}
          >
            {label}
          </motion.span>
        )}
      </AnimatePresence>
    </button>
  );
}
