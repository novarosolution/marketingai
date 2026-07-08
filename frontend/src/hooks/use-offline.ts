"use client";

import { useCallback, useEffect, useState } from "react";
import { getApiBase } from "@/lib/api-base";
import { authHeaders } from "@/lib/auth-token";
import { flushOfflineQueue, type QueuedAction } from "@/lib/offline-queue";

export function useOnlineStatus() {
  const [online, setOnline] = useState(true);
  useEffect(() => {
    setOnline(typeof navigator !== "undefined" ? navigator.onLine : true);
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);
  return online;
}

export function useOfflineSync(onSynced?: () => void) {
  const online = useOnlineStatus();

  const sync = useCallback(async () => {
    if (!navigator.onLine) return;
    const base = `${getApiBase()}/api`;
    const result = await flushOfflineQueue(async (item: QueuedAction) => {
      return fetch(`${base}${item.url}`, {
        method: item.method,
        headers: { "Content-Type": "application/json", ...authHeaders() },
        credentials: "include",
        body: item.body != null ? JSON.stringify(item.body) : undefined,
      });
    });
    if (result.synced > 0) onSynced?.();
    return result;
  }, [onSynced]);

  useEffect(() => {
    if (online) sync();
  }, [online, sync]);

  return { online, sync };
}
