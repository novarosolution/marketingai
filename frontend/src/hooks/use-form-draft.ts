"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type DraftStatus = "idle" | "saving" | "saved";

/** Autosave form values to localStorage with debounced "saved" feedback. */
export function useFormDraft<T extends Record<string, unknown>>({
  storageKey,
  initial,
  enabled = true,
  debounceMs = 700,
}: {
  storageKey: string;
  initial: T;
  enabled?: boolean;
  debounceMs?: number;
}) {
  const fullKey = `novaro_draft_${storageKey}`;

  const [values, setValues] = useState<T>(() => {
    if (typeof window === "undefined" || !enabled) return initial;
    try {
      const raw = localStorage.getItem(fullKey);
      if (raw) return { ...initial, ...JSON.parse(raw) } as T;
    } catch {
      /* ignore */
    }
    return initial;
  });
  const [status, setStatus] = useState<DraftStatus>("idle");
  const [dirty, setDirty] = useState(false);
  const timerRef = useRef<ReturnType<typeof setTimeout>>();

  const persist = useCallback(
    (next: T) => {
      if (!enabled) return;
      setStatus("saving");
      clearTimeout(timerRef.current);
      timerRef.current = setTimeout(() => {
        try {
          localStorage.setItem(fullKey, JSON.stringify(next));
          setStatus("saved");
          setTimeout(() => setStatus("idle"), 2200);
        } catch {
          setStatus("idle");
        }
      }, debounceMs);
    },
    [debounceMs, enabled, fullKey]
  );

  const update = useCallback(
    (patch: Partial<T>) => {
      setValues((prev) => {
        const next = { ...prev, ...patch };
        persist(next);
        return next;
      });
      setDirty(true);
    },
    [persist]
  );

  const setField = useCallback(
    <K extends keyof T>(field: K, value: T[K]) => {
      setValues((prev) => {
        const next = { ...prev, [field]: value };
        persist(next);
        return next;
      });
      setDirty(true);
    },
    [persist]
  );

  const clearDraft = useCallback(() => {
    clearTimeout(timerRef.current);
    try {
      localStorage.removeItem(fullKey);
    } catch {
      /* ignore */
    }
    setValues(initial);
    setDirty(false);
    setStatus("idle");
  }, [fullKey, initial]);

  const resetDirty = useCallback(() => setDirty(false), []);

  useEffect(() => () => clearTimeout(timerRef.current), []);

  return { values, setValues, update, setField, status, dirty, clearDraft, resetDirty };
}
