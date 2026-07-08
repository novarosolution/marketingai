"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
} from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Btn } from "@/components/ui/btn";
import { cn } from "@/lib/cn";
import { MOTION } from "@/lib/tokens";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";

export type ConfirmOptions = {
  title: string;
  message: string;
  confirmLabel?: string;
  cancelLabel?: string;
  variant?: "danger" | "default";
};

type PendingConfirm = ConfirmOptions & {
  resolve: (value: boolean) => void;
};

const ConfirmContext = createContext<
  ((options: ConfirmOptions) => Promise<boolean>) | null
>(null);

export function ConfirmProvider({ children }: { children: React.ReactNode }) {
  const [pending, setPending] = useState<PendingConfirm | null>(null);

  const confirm = useCallback((options: ConfirmOptions) => {
    return new Promise<boolean>((resolve) => {
      setPending({ ...options, resolve });
    });
  }, []);

  const close = (value: boolean) => {
    pending?.resolve(value);
    setPending(null);
  };

  const value = useMemo(() => confirm, [confirm]);

  return (
    <ConfirmContext.Provider value={value}>
      {children}
      <ConfirmDialog
        open={!!pending}
        options={pending ?? undefined}
        onConfirm={() => close(true)}
        onCancel={() => close(false)}
      />
    </ConfirmContext.Provider>
  );
}

export function useConfirm() {
  const ctx = useContext(ConfirmContext);
  if (!ctx) throw new Error("useConfirm must be used within ConfirmProvider");
  return ctx;
}

function ConfirmDialog({
  open,
  options,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  options?: ConfirmOptions;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const reduced = usePrefersReducedMotion();
  const titleId = useId();
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    panelRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onCancel]);

  if (!options) return null;

  const isDanger = options.variant === "danger";

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            className="fixed inset-0 z-confirm-backdrop bg-[var(--modal-backdrop)] backdrop-blur-sm"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: reduced ? 0 : MOTION.fast }}
            onClick={onCancel}
            aria-hidden
          />
          <div className="fixed inset-0 z-confirm flex items-center justify-center p-4">
            <motion.div
              ref={panelRef}
              tabIndex={-1}
              role="alertdialog"
              aria-modal="true"
              aria-labelledby={titleId}
              className="glass-card w-full max-w-md p-6 outline-none"
              initial={reduced ? { opacity: 0 } : { opacity: 0, scale: 0.96, y: 8 }}
              animate={reduced ? { opacity: 1 } : { opacity: 1, scale: 1, y: 0 }}
              exit={reduced ? { opacity: 0 } : { opacity: 0, scale: 0.96, y: 8 }}
              transition={{ duration: reduced ? 0.01 : MOTION.normal }}
            >
              <h2
                id={titleId}
                className="type-h3 text-text-primary"
              >
                {options.title}
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-text-secondary">
                {options.message}
              </p>
              <div className="mt-6 flex justify-end gap-2">
                <Btn variant="ghost" onClick={onCancel}>
                  {options.cancelLabel ?? "Cancel"}
                </Btn>
                <Btn
                  variant={isDanger ? "danger" : "primary"}
                  onClick={onConfirm}
                >
                  {options.confirmLabel ?? "Confirm"}
                </Btn>
              </div>
            </motion.div>
          </div>
        </>
      )}
    </AnimatePresence>
  );
}

/** Simple modal shell for forms / content (non-destructive). */
export function Modal({
  open,
  onClose,
  title,
  children,
  footer,
  size = "md",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
  size?: "sm" | "md" | "lg";
}) {
  const reduced = usePrefersReducedMotion();
  const titleId = useId();
  const sizeClass =
    size === "sm" ? "max-w-sm" : size === "lg" ? "max-w-2xl" : "max-w-md";

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            className="fixed inset-0 z-modal-backdrop bg-[var(--modal-backdrop)] backdrop-blur-sm"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: reduced ? 0 : MOTION.fast }}
            onClick={onClose}
            aria-hidden
          />
          <div className="fixed inset-0 z-modal flex items-center justify-center p-4">
            <motion.div
              role="dialog"
              aria-modal="true"
              aria-labelledby={titleId}
              className={cn("glass-card w-full p-6", sizeClass)}
              initial={reduced ? { opacity: 0 } : { opacity: 0, scale: 0.96 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.96 }}
              transition={{ duration: reduced ? 0.01 : MOTION.normal }}
            >
              <div className="mb-4 flex items-center justify-between gap-2">
                <h2
                  id={titleId}
                  className="type-h3 text-text-primary"
                >
                  {title}
                </h2>
                <button
                  type="button"
                  onClick={onClose}
                  className="interactive-subtle flex h-8 w-8 items-center justify-center rounded-card text-text-muted hover:bg-navy-raised/60 hover:text-text-primary"
                  aria-label="Close modal"
                >
                  ✕
                </button>
              </div>
              {children}
              {footer && <div className="mt-4 border-t border-border-hairline pt-4">{footer}</div>}
            </motion.div>
          </div>
        </>
      )}
    </AnimatePresence>
  );
}
