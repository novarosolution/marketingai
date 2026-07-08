"use client";

import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/cn";
import { MOTION } from "@/lib/tokens";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";
import type { ToastUndo } from "@/contexts/toast-context";

export type ToastType = "error" | "success" | "info" | "loading";

export interface ToastItem {
  id: string;
  message: string;
  type: ToastType;
  dismissible?: boolean;
  undo?: ToastUndo;
  loading?: boolean;
}

const TOAST_ICON: Record<ToastType, string> = {
  error: "✕",
  success: "✓",
  info: "ℹ",
  loading: "◌",
};

const TOAST_STYLE: Record<ToastType, string> = {
  error: "border-status-red/40",
  success: "border-status-green/40",
  info: "border-accent-royal/40",
  loading: "border-accent-cyan/40",
};

const TOAST_ICON_STYLE: Record<ToastType, string> = {
  error: "text-status-red bg-status-red/10",
  success: "text-status-green bg-status-green/10",
  info: "text-accent-royal bg-accent-royal/10",
  loading: "text-accent-cyan bg-accent-cyan/10",
};

export function ToastStack({
  toasts,
  onDismiss,
}: {
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
}) {
  const reduced = usePrefersReducedMotion();

  return (
    <div
      className="pointer-events-none fixed bottom-4 right-4 z-toast flex w-full max-w-sm flex-col gap-2 px-4 sm:px-0"
      aria-live="polite"
      aria-label="Toast notifications"
      data-testid="toast-stack"
    >
      <AnimatePresence mode="popLayout">
        {toasts.map((t) => (
          <motion.div
            key={t.id}
            layout
            initial={reduced ? { opacity: 0 } : { opacity: 0, x: 16, scale: 0.98 }}
            animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={reduced ? { opacity: 0 } : { opacity: 0, x: 8, scale: 0.98 }}
            transition={{ duration: reduced ? 0.01 : MOTION.normal, ease: [0.22, 1, 0.36, 1] }}
            className={cn(
              "pointer-events-auto flex items-start gap-2.5 rounded-card-lg border bg-surface-card/95 px-4 py-3 text-sm shadow-panel backdrop-blur-md",
              TOAST_STYLE[t.type]
            )}
            data-testid={`toast-${t.type}`}
          >
            <span
              className={cn(
                "mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-xs font-bold",
                TOAST_ICON_STYLE[t.type],
                t.loading && "animate-spin"
              )}
              aria-hidden
            >
              {TOAST_ICON[t.type]}
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-text-primary">{t.message}</p>
              {t.undo && (
                <button
                  type="button"
                  className="mt-1.5 type-caption font-medium text-accent-cyan hover:underline"
                  data-testid="toast-undo"
                  onClick={() => {
                    t.undo?.onUndo();
                    onDismiss(t.id);
                  }}
                >
                  {t.undo.label ?? "Undo"}
                </button>
              )}
            </div>
            {t.dismissible !== false && (
              <button
                type="button"
                onClick={() => onDismiss(t.id)}
                className="interactive-subtle -mr-1 shrink-0 rounded-sm px-1.5 py-0.5 text-text-muted hover:text-text-primary"
                aria-label="Dismiss notification"
              >
                ✕
              </button>
            )}
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}
