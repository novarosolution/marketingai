"use client";

import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
} from "react";
import { ToastStack, type ToastItem, type ToastType } from "@/components/ui/toast-stack";

export type { ToastType };

export type ToastUndo = {
  label?: string;
  onUndo: () => void;
};

export type ToastOptions = {
  type?: ToastType;
  duration?: number;
  dismissible?: boolean;
  undo?: ToastUndo;
  loading?: boolean;
};

interface ToastContextValue {
  toast: (message: string, typeOrOptions?: ToastType | ToastOptions) => string;
  dismiss: (id: string) => void;
  loading: (message: string) => string;
}

const ToastContext = createContext<ToastContextValue | null>(null);

const DEFAULT_DURATION: Record<ToastType, number> = {
  error: 6000,
  success: 4500,
  info: 4500,
  loading: 0,
};

function normalizeOptions(
  typeOrOptions?: ToastType | ToastOptions
): ToastOptions {
  if (!typeOrOptions) return { type: "error" };
  if (typeof typeOrOptions === "string") return { type: typeOrOptions };
  return typeOrOptions;
}

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: string) => {
    setToasts((t) => t.filter((x) => x.id !== id));
  }, []);

  const toast = useCallback(
    (message: string, typeOrOptions?: ToastType | ToastOptions) => {
      const opts = normalizeOptions(typeOrOptions);
      const id = crypto.randomUUID();
      const type = opts.type ?? "error";
      const duration =
        opts.duration ??
        (opts.undo ? 8000 : DEFAULT_DURATION[type]);

      const item: ToastItem = {
        id,
        message,
        type,
        dismissible: opts.dismissible ?? true,
        undo: opts.undo,
        loading: opts.loading ?? type === "loading",
      };

      setToasts((t) => [...t.slice(-4), item]);

      if (duration > 0) {
        window.setTimeout(() => dismiss(id), duration);
      }

      return id;
    },
    [dismiss]
  );

  const loading = useCallback(
    (message: string) => toast(message, { type: "loading", dismissible: false }),
    [toast]
  );

  const value = useMemo(
    () => ({ toast, dismiss, loading }),
    [toast, dismiss, loading]
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      <ToastStack toasts={toasts} onDismiss={dismiss} />
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used within ToastProvider");
  return ctx;
}

export function getErrorMessage(err: unknown): string {
  if (err && typeof err === "object" && "response" in err) {
    const res = (err as { response?: { data?: { detail?: string } } }).response;
    const detail = res?.data?.detail;
    if (typeof detail === "string") return detail;
  }
  if (err instanceof Error) return err.message;
  return "Something went wrong";
}
