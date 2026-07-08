"use client";

import { useEffect, useId, useRef } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { cn } from "@/lib/cn";
import { motionTransition, springTransition } from "@/lib/motion-presets";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";

export function BottomSheet({
  open,
  onClose,
  title,
  children,
  footer,
  testId,
}: {
  open: boolean;
  onClose: () => void;
  title?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
  testId?: string;
}) {
  const reduced = usePrefersReducedMotion();
  const titleId = useId();
  const panelRef = useRef<HTMLDivElement>(null);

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
            className="fixed inset-0 z-drawer-backdrop bg-navy-deep/70 backdrop-blur-sm"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={motionTransition(reduced, 0.2)}
            onClick={onClose}
            aria-hidden
          />
          <motion.div
            ref={panelRef}
            tabIndex={-1}
            role="dialog"
            aria-modal="true"
            aria-labelledby={title ? titleId : undefined}
            data-testid={testId}
            className={cn(
              "fixed inset-x-0 bottom-0 z-drawer flex max-h-[85vh] flex-col",
              "rounded-t-2xl border border-border-hairline bg-navy-base/98 backdrop-blur-xl outline-none",
              "pb-[env(safe-area-inset-bottom)]"
            )}
            initial={reduced ? { opacity: 0 } : { y: "100%" }}
            animate={reduced ? { opacity: 1 } : { y: 0 }}
            exit={reduced ? { opacity: 0 } : { y: "100%" }}
            transition={springTransition(reduced)}
            drag={reduced ? false : "y"}
            dragConstraints={{ top: 0, bottom: 0 }}
            dragElastic={0.2}
            onDragEnd={(_, info) => {
              if (info.offset.y > 80 || info.velocity.y > 400) onClose();
            }}
          >
            <div className="flex justify-center py-2" aria-hidden>
              <div className="h-1 w-10 rounded-full bg-border-hairline" />
            </div>
            {title && (
              <div className="border-b border-border-hairline px-4 pb-3">
                <h2 id={titleId} className="font-heading text-base font-semibold text-text-primary">
                  {title}
                </h2>
              </div>
            )}
            <div className="flex-1 overflow-y-auto px-4 py-3">{children}</div>
            {footer && <div className="border-t border-border-hairline px-4 py-3">{footer}</div>}
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
