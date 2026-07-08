"use client";

import { useCallback, useMemo, useState } from "react";

export type SavedView<T extends Record<string, unknown>> = {
  id: string;
  name: string;
  filters: T;
  createdAt: string;
};

function storageKey(moduleKey: string) {
  return `novaro-saved-views-${moduleKey}`;
}

function loadViews<T extends Record<string, unknown>>(
  moduleKey: string
): SavedView<T>[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = localStorage.getItem(storageKey(moduleKey));
    return raw ? (JSON.parse(raw) as SavedView<T>[]) : [];
  } catch {
    return [];
  }
}

function persistViews<T extends Record<string, unknown>>(
  moduleKey: string,
  views: SavedView<T>[]
) {
  localStorage.setItem(storageKey(moduleKey), JSON.stringify(views));
}

/** Persist filter presets per module in localStorage. */
export function useSavedViews<T extends Record<string, unknown>>(
  moduleKey: string
) {
  const [views, setViews] = useState<SavedView<T>[]>(() =>
    loadViews<T>(moduleKey)
  );
  const [activeViewId, setActiveViewId] = useState<string | null>(null);

  const activeView = useMemo(
    () => views.find((v) => v.id === activeViewId) ?? null,
    [views, activeViewId]
  );

  const saveView = useCallback(
    (name: string, filters: T) => {
      const view: SavedView<T> = {
        id: crypto.randomUUID(),
        name,
        filters,
        createdAt: new Date().toISOString(),
      };
      setViews((prev) => {
        const next = [...prev, view];
        persistViews(moduleKey, next);
        return next;
      });
      setActiveViewId(view.id);
      return view;
    },
    [moduleKey]
  );

  const deleteView = useCallback(
    (id: string) => {
      setViews((prev) => {
        const next = prev.filter((v) => v.id !== id);
        persistViews(moduleKey, next);
        return next;
      });
      if (activeViewId === id) setActiveViewId(null);
    },
    [moduleKey, activeViewId]
  );

  return {
    views,
    activeViewId,
    activeView,
    setActiveViewId,
    saveView,
    deleteView,
  };
}
