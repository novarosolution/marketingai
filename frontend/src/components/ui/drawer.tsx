"use client";

import { useEffect, useId, useRef } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { cn } from "@/lib/cn";
import { springTransition } from "@/lib/motion-presets";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";
import { MOTION } from "@/lib/tokens";

export function Drawer({
  open,
  onClose,
  title,
  subtitle,
  children,
  footer,
  className,
  testId,
  width = "max-w-lg",
  headerMeta,
  headerActions,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
  className?: string;
  testId?: string;
  width?: string;
  headerMeta?: React.ReactNode;
  headerActions?: React.ReactNode;
}) {
  const reduced = usePrefersReducedMotion();
  const titleId = useId();
  const panelRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    panelRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener("keydown", onKey);
    };
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            className="fixed inset-0 z-drawer-backdrop bg-[var(--modal-backdrop)] backdrop-blur-sm"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: reduced ? 0 : MOTION.normal }}
            onClick={onClose}
            aria-hidden
          />
          <motion.aside
            ref={panelRef}
            tabIndex={-1}
            role="dialog"
            aria-modal="true"
            aria-labelledby={titleId}
            data-testid={testId}
            className={cn(
              "fixed right-0 top-0 z-drawer flex h-full w-full flex-col border-l border-border-hairline bg-navy-base/95 backdrop-blur-xl outline-none",
              width,
              className
            )}
            initial={reduced ? { opacity: 0 } : { x: "100%" }}
            animate={reduced ? { opacity: 1 } : { x: 0 }}
            exit={reduced ? { opacity: 0 } : { x: "100%" }}
            transition={springTransition(reduced)}
          >
            <div className="flex items-start justify-between gap-3 border-b border-border-hairline px-5 py-4">
              <div className="min-w-0 flex-1">
                <h2
                  id={titleId}
                  className="truncate type-h3 text-text-primary"
                >
                  {title}
                </h2>
                {subtitle && (
                  <p className="mt-0.5 truncate text-sm text-text-muted">{subtitle}</p>
                )}
                {headerMeta && <div className="mt-2 flex flex-wrap gap-1.5">{headerMeta}</div>}
              </div>
              <div className="flex shrink-0 items-center gap-1">
                {headerActions}
                <button
                  type="button"
                  onClick={onClose}
                  className="interactive-subtle rounded-card p-2 text-text-muted hover:bg-navy-raised/60"
                  aria-label="Close drawer"
                >
                  ✕
                </button>
              </div>
            </div>
            <div className="flex-1 overflow-y-auto px-5 py-4">{children}</div>
            {footer && (
              <div className="border-t border-border-hairline px-5 py-3">{footer}</div>
            )}
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
