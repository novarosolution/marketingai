"use client";

import { useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/contexts/auth-context";
import { api } from "@/lib/api";
import {
  queryKeysForNotificationType,
  type NotificationSyncResponse,
} from "@/lib/notifications";

const POLL_MS = 15_000;

/** Polls notification sync endpoint and invalidates relevant queries. */
export function RealtimeSyncProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const lastSync = useRef<string>(new Date(0).toISOString());
  const seenIds = useRef<Set<string>>(new Set());

  useEffect(() => {
    if (!user) return;

    let active = true;

    const sync = async () => {
      if (!active || document.hidden) return;
      try {
        const { data } = await api.get<NotificationSyncResponse>("/notifications/sync", {
          params: { since: lastSync.current },
        });
        lastSync.current = data.serverTime;

        queryClient.setQueryData(["notifications-unread"], data.unreadCount);

        for (const item of data.newItems) {
          if (seenIds.current.has(item._id)) continue;
          seenIds.current.add(item._id);
          for (const key of queryKeysForNotificationType(item.type)) {
            queryClient.invalidateQueries({ queryKey: key });
          }
        }

        if (data.newItems.length > 0) {
          queryClient.invalidateQueries({ queryKey: ["notifications"] });
        }
      } catch {
        /* offline or unauthenticated — skip */
      }
    };

    sync();
    const timer = window.setInterval(sync, POLL_MS);

    const onVisible = () => {
      if (!document.hidden) sync();
    };
    document.addEventListener("visibilitychange", onVisible);

    return () => {
      active = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [user, queryClient]);

  return children;
}
