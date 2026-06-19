"use client";

import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/cn";
import { MOTION } from "@/lib/tokens";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";

type ToastType = "error" | "success" | "info";

const TOAST_ICON: Record<ToastType, string> = {
  error: "✕",
  success: "✓",
  info: "ℹ",
};

const TOAST_STYLE: Record<ToastType, string> = {
  error: "border-status-red/40 text-status-red",
  success: "border-status-green/40 text-status-green",
  info: "border-accent-royal/40 text-text-primary",
};

interface ToastItem {
  id: string;
  message: string;
  type: ToastType;
}

export function ToastStack({ toasts }: { toasts: ToastItem[] }) {
  const reduced = usePrefersReducedMotion();

  return (
    <div
      className="pointer-events-none fixed bottom-4 right-4 z-toast flex max-w-sm flex-col gap-2"
      aria-live="polite"
      aria-label="Notifications"
    >
      <AnimatePresence>
        {toasts.map((t) => (
          <motion.div
            key={t.id}
            initial={reduced ? { opacity: 0 } : { opacity: 0, y: 12, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={reduced ? { opacity: 0 } : { opacity: 0, y: 8 }}
            transition={{ duration: reduced ? 0.01 : MOTION.normal }}
            className={cn(
              "pointer-events-auto flex items-start gap-2.5 rounded-card-lg border bg-navy-base/95 px-4 py-3 text-sm shadow-glow backdrop-blur-md",
              TOAST_STYLE[t.type]
            )}
          >
            <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-current/10 text-xs font-bold">
              {TOAST_ICON[t.type]}
            </span>
            <span className="text-text-primary">{t.message}</span>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}
