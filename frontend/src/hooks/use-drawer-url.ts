"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

/** Sync drawer open state with a URL search param for deep-linking. */
export function useDrawerUrl<T extends { _id: string }>({
  paramKey,
  fetchById,
  enabled = true,
}: {
  paramKey: string;
  fetchById: (id: string) => Promise<T>;
  enabled?: boolean;
}) {
  const searchParams = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const fetchRef = useRef(fetchById);
  fetchRef.current = fetchById;
  const [record, setRecord] = useState<T | null>(null);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);

  const paramId = searchParams.get(paramKey);

  const close = useCallback(() => {
    setOpen(false);
    setRecord(null);
    const params = new URLSearchParams(searchParams.toString());
    params.delete(paramKey);
    const qs = params.toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }, [paramKey, pathname, router, searchParams]);

  const openRecord = useCallback(
    (item: T) => {
      setRecord(item);
      setOpen(true);
      const params = new URLSearchParams(searchParams.toString());
      params.set(paramKey, item._id);
      router.replace(`${pathname}?${params.toString()}`, { scroll: false });
    },
    [paramKey, pathname, router, searchParams]
  );

  useEffect(() => {
    if (!enabled || !paramId) {
      if (!paramId) setOpen(false);
      return;
    }
    let cancelled = false;
    setOpen(true);
    setLoading(true);
    fetchRef
      .current(paramId)
      .then((data) => {
        if (!cancelled) setRecord(data);
      })
      .catch(() => {
        if (!cancelled) close();
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [paramId, enabled, close]);

  return { record, open, loading, openRecord, close, setRecord };
}
