"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import type { Notification, Paginated } from "@/lib/types";

export function NotificationsBell() {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const queryClient = useQueryClient();

  const { data: unread } = useQuery({
    queryKey: ["notifications-unread"],
    queryFn: async () => {
      const { data } = await api.get<{ count: number }>("/notifications/unread-count");
      return data.count;
    },
    refetchInterval: 30_000,
  });

  const { data: notifications } = useQuery({
    queryKey: ["notifications"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Notification>>("/notifications", {
        params: { pageSize: 20 },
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

  useEffect(() => {
    function onClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="relative rounded-card p-2 text-text-secondary hover:text-text-primary hover:bg-navy-base/60"
        aria-label="Notifications"
      >
        <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"
          />
        </svg>
        {(unread ?? 0) > 0 && (
          <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-status-red px-1 text-[10px] font-bold text-white">
            {unread! > 9 ? "9+" : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 top-full z-50 mt-2 w-80 rounded-card-lg border border-border-hairline bg-navy-base shadow-xl">
          <div className="flex items-center justify-between border-b border-border-hairline px-4 py-3">
            <p className="font-heading text-sm font-medium">Notifications</p>
            <button
              type="button"
              className="text-xs text-accent-cyan"
              onClick={() => markAll.mutate()}
            >
              Mark all read
            </button>
          </div>
          <ul className="max-h-80 overflow-y-auto">
            {!notifications?.length ? (
              <li className="px-4 py-6 text-center text-sm text-text-muted">All caught up</li>
            ) : (
              notifications.map((n) => (
                <li
                  key={n._id}
                  className={cn(
                    "border-b border-border-hairline/50 px-4 py-3 text-sm cursor-pointer hover:bg-navy-deep/40",
                    !n.read && "bg-accent-royal/5"
                  )}
                  onClick={() => {
                    if (!n.read) markOne.mutate(n._id);
                    setOpen(false);
                  }}
                >
                  <p className="font-medium text-xs">{n.title}</p>
                  {n.body && (
                    <p className="text-text-muted text-xs mt-0.5 line-clamp-2">{n.body}</p>
                  )}
                  <p className="text-[10px] text-text-muted mt-1">
                    {new Date(n.createdAt).toLocaleString()}
                  </p>
                </li>
              ))
            )}
          </ul>
          <div className="border-t border-border-hairline px-4 py-2">
            <Link href="/tasks" className="text-xs text-accent-cyan" onClick={() => setOpen(false)}>
              Open tasks board →
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
