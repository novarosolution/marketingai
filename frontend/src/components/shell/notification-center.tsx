"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import type { Notification, Paginated } from "@/lib/types";
import {
  NOTIFICATION_FILTERS,
  formatNotificationTime,
  notificationHref,
  notificationMeta,
  type NotificationFilter,
} from "@/lib/notifications";

type NotificationCenterProps = {
  open: boolean;
  onClose: () => void;
};

export function NotificationCenter({ open, onClose }: NotificationCenterProps) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState<NotificationFilter>("all");
  const panelRef = useRef<HTMLDivElement>(null);

  const { data: unread } = useQuery({
    queryKey: ["notifications-unread"],
    queryFn: async () => {
      const { data } = await api.get<{ count: number }>("/notifications/unread-count");
      return data.count;
    },
    refetchInterval: open ? 15_000 : 30_000,
  });

  const { data: notifications, isLoading } = useQuery({
    queryKey: ["notifications", filter],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Notification>>("/notifications", {
        params: {
          pageSize: 30,
          ...(filter !== "all" ? { type: filter } : {}),
        },
      });
      return data.items;
    },
    enabled: open,
  });

  const markAll = useMutation({
    mutationFn: async () => {
      await api.post("/notifications/mark-read", { ids: [] });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
      queryClient.invalidateQueries({ queryKey: ["notifications-unread"] });
    },
  });

  const markOne = useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/notifications/${id}/read`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
      queryClient.invalidateQueries({ queryKey: ["notifications-unread"] });
    },
  });

  const handleSelect = useCallback(
    (n: Notification) => {
      if (!n.read) markOne.mutate(n._id);
      onClose();
      router.push(notificationHref(n));
    },
    [markOne, onClose, router]
  );

  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <>
      <div
        className="fixed inset-0 z-[90] bg-[var(--modal-backdrop)] backdrop-blur-sm sm:hidden"
        onClick={onClose}
        aria-hidden
      />
      <div
        ref={panelRef}
        className={cn(
          "fixed z-[91] flex flex-col overflow-hidden border border-border-hairline bg-surface-card shadow-4",
          "inset-x-0 bottom-0 max-h-[85vh] rounded-t-card-lg sm:absolute sm:inset-auto sm:right-0 sm:top-full sm:mt-2 sm:w-[22rem] sm:max-h-[32rem] sm:rounded-card-lg"
        )}
        data-testid="notification-center"
        role="dialog"
        aria-label="Notifications"
      >
        <header className="flex items-center justify-between border-b border-divider px-4 py-3">
          <div>
            <p className="type-label text-text-primary">Notifications</p>
            {(unread ?? 0) > 0 && (
              <p className="type-caption text-text-muted">{unread} unread</p>
            )}
          </div>
          <div className="flex items-center gap-2">
            {(unread ?? 0) > 0 && (
              <button
                type="button"
                className="type-caption text-accent-cyan hover:underline"
                onClick={() => markAll.mutate()}
                data-testid="mark-all-read"
              >
                Mark all read
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              className="interactive-subtle rounded-sm px-1.5 text-text-muted sm:hidden"
              aria-label="Close notifications"
            >
              ✕
            </button>
          </div>
        </header>

        <div className="flex gap-1 overflow-x-auto border-b border-divider px-3 py-2">
          {NOTIFICATION_FILTERS.map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => setFilter(f.id)}
              data-testid={`notification-filter-${f.id}`}
              className={cn(
                "shrink-0 rounded-full px-2.5 py-1 type-caption transition-colors",
                filter === f.id
                  ? "bg-accent-royal/15 text-text-primary font-medium"
                  : "text-text-muted hover:text-text-secondary"
              )}
            >
              {f.label}
            </button>
          ))}
        </div>

        <ul className="flex-1 overflow-y-auto">
          {isLoading ? (
            <li className="px-4 py-8 text-center type-caption text-text-muted">Loading…</li>
          ) : !notifications?.length ? (
            <li className="px-4 py-10 text-center">
              <p className="text-2xl" aria-hidden>
                ✓
              </p>
              <p className="mt-2 type-body text-text-secondary">All caught up</p>
              <p className="type-caption text-text-muted">No notifications in this category</p>
            </li>
          ) : (
            notifications.map((n) => {
              const meta = notificationMeta(n.type);
              return (
                <li key={n._id}>
                  <button
                    type="button"
                    onClick={() => handleSelect(n)}
                    data-testid={`notification-item-${n._id}`}
                    className={cn(
                      "flex w-full gap-3 border-b border-divider px-4 py-3 text-left transition-colors hover:bg-navy-deep/30",
                      !n.read && "bg-accent-royal/5"
                    )}
                  >
                    <span
                      className={cn(
                        "mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-navy-raised text-sm",
                        meta.accent
                      )}
                      aria-hidden
                    >
                      {meta.icon}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-start justify-between gap-2">
                        <span className="type-caption font-medium text-text-primary line-clamp-1">
                          {n.title}
                        </span>
                        {!n.read && (
                          <span
                            className="mt-1 h-2 w-2 shrink-0 rounded-full bg-accent-cyan"
                            aria-label="Unread"
                          />
                        )}
                      </span>
                      {n.body && (
                        <span className="mt-0.5 block type-caption text-text-muted line-clamp-2">
                          {n.body}
                        </span>
                      )}
                      <span className="mt-1 flex items-center gap-2 type-micro normal-case tracking-normal text-text-disabled">
                        <span>{meta.label}</span>
                        <span aria-hidden>·</span>
                        <span>{formatNotificationTime(n.createdAt)}</span>
                      </span>
                    </span>
                  </button>
                </li>
              );
            })
          )}
        </ul>

        <footer className="border-t border-divider px-4 py-2.5">
          <Link
            href="/settings?tab=notifications"
            className="type-caption text-accent-cyan hover:underline"
            onClick={onClose}
          >
            Notification preferences →
          </Link>
        </footer>
      </div>
    </>
  );
}
