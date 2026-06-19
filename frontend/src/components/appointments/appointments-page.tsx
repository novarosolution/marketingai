"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { Appointment, AvailabilitySettings, Paginated } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

const TABS = ["Calendar", "Settings"] as const;
const DAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
function startOfWeek(d: Date) {
  const x = new Date(d);
  x.setDate(x.getDate() - ((x.getDay() + 6) % 7));
  x.setHours(0, 0, 0, 0);
  return x;
}

function addDays(d: Date, n: number) {
  const x = new Date(d);
  x.setDate(x.getDate() + n);
  return x;
}

export function AppointmentsPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<(typeof TABS)[number]>("Calendar");
  const [weekStart, setWeekStart] = useState(() => startOfWeek(new Date()));

  const range = useMemo(() => {
    const from = weekStart;
    const to = addDays(from, 7);
    return { from: from.toISOString(), to: to.toISOString() };
  }, [weekStart]);

  const { data: appointments, isLoading } = useQuery({
    queryKey: ["appointments", clientId, range.from],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Appointment>>("/appointments", {
        params: { clientId, pageSize: 200, from: range.from, to: range.to },
      });
      return data.items.filter((a) => a.status !== "cancelled");
    },
    enabled: !!clientId && tab === "Calendar",
  });

  const { data: settings, isLoading: settingsLoading } = useQuery({
    queryKey: ["availability", clientId],
    queryFn: async () => {
      const { data } = await api.get<AvailabilitySettings>("/availability", {
        params: { clientId },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const [slug, setSlug] = useState("");
  const [reminderHours, setReminderHours] = useState(24);
  const [servicesText, setServicesText] = useState("");

  useEffect(() => {
    if (settings) {
      setSlug(settings.bookingSlug);
      setReminderHours(settings.reminderHoursBefore);
      setServicesText(
        settings.services.map((s) => `${s.name}:${s.durationMinutes}`).join("\n")
      );
    }
  }, [settings]);

  const saveSettings = useMutation({
    mutationFn: async () => {
      const services = servicesText
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean)
        .map((line) => {
          const [name, dur] = line.split(":");
          return { name: name.trim(), durationMinutes: parseInt(dur || "30", 10) };
        });
      const { data } = await api.patch<AvailabilitySettings>(
        "/availability",
        {
          bookingSlug: slug,
          reminderHoursBefore: reminderHours,
          services,
          reminderChannels: ["whatsapp", "sms"],
        },
        { params: { clientId } }
      );
      return data;
    },
    onSuccess: () => {
      toast("Booking settings saved", "success");
      queryClient.invalidateQueries({ queryKey: ["availability", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const cancelAppt = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/appointments/${id}`);
    },
    onSuccess: () => {
      toast("Appointment cancelled", "success");
      queryClient.invalidateQueries({ queryKey: ["appointments", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const byDay = useMemo(() => {
    const map = new Map<string, Appointment[]>();
    for (let i = 0; i < 7; i++) {
      map.set(addDays(weekStart, i).toDateString(), []);
    }
    for (const a of appointments || []) {
      const key = new Date(a.start).toDateString();
      if (map.has(key)) map.get(key)!.push(a);
    }
    return map;
  }, [appointments, weekStart]);

  if (!clientId) {
    return <EmptyState title="Select a client" description="Choose a client to manage appointments." />;
  }

  const bookUrl =
    typeof window !== "undefined" && settings?.bookingSlug
      ? `${window.location.origin}/book/${settings.bookingSlug}`
      : "";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-2">
        {TABS.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={cn(
              "rounded-card px-4 py-2 text-sm font-medium",
              tab === t
                ? "bg-accent-royal/20 text-accent-cyan border border-accent-royal/30"
                : "text-text-secondary border border-transparent"
            )}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "Calendar" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between gap-2">
            <Btn variant="ghost" onClick={() => setWeekStart(addDays(weekStart, -7))}>
              ← Prev
            </Btn>
            <p className="text-sm text-text-muted">
              {weekStart.toLocaleDateString()} – {addDays(weekStart, 6).toLocaleDateString()}
            </p>
            <Btn variant="ghost" onClick={() => setWeekStart(addDays(weekStart, 7))}>
              Next →
            </Btn>
          </div>

          {isLoading ? (
            <PanelSkeleton />
          ) : (
            <div className="grid gap-3 md:grid-cols-7">
              {DAY_LABELS.map((label, i) => {
                const day = addDays(weekStart, i);
                const items = byDay.get(day.toDateString()) || [];
                return (
                  <div
                    key={label}
                    className="rounded-card border border-border-hairline bg-navy-deep/40 p-2 min-h-[120px]"
                  >
                    <p className="text-xs font-medium text-text-muted mb-2">
                      {label} {day.getDate()}
                    </p>
                    <ul className="space-y-1">
                      {items.map((a) => (
                        <li
                          key={a._id}
                          className="rounded-card bg-navy-base/60 px-2 py-1 text-[11px]"
                        >
                          <p className="font-medium truncate">{a.service}</p>
                          <p className="text-text-muted">
                            {new Date(a.start).toLocaleTimeString([], {
                              hour: "2-digit",
                              minute: "2-digit",
                            })}
                          </p>
                          <p className="truncate text-text-secondary">{a.contactName}</p>
                          <button
                            type="button"
                            className="text-[10px] text-status-red mt-0.5"
                            onClick={() => cancelAppt.mutate(a._id)}
                          >
                            Cancel
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {tab === "Settings" && (
        <Panel title="Booking settings">
          {settingsLoading ? (
            <PanelSkeleton />
          ) : (
            <div className="space-y-4 text-sm max-w-lg">
              {bookUrl && (
                <div className="rounded-card border border-accent-royal/30 bg-accent-royal/5 p-3">
                  <p className="text-xs text-text-muted mb-1">Public booking page</p>
                  <a href={bookUrl} target="_blank" rel="noreferrer" className="text-accent-cyan break-all">
                    {bookUrl}
                  </a>
                </div>
              )}
              <label className="block">
                <span className="text-text-muted text-xs">Booking slug (/book/…)</span>
                <input
                  value={slug}
                  onChange={(e) => setSlug(e.target.value)}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
                />
              </label>
              <label className="block">
                <span className="text-text-muted text-xs">Reminder hours before</span>
                <input
                  type="number"
                  value={reminderHours}
                  onChange={(e) => setReminderHours(Number(e.target.value))}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
                />
              </label>
              <label className="block">
                <span className="text-text-muted text-xs">
                  Services (one per line: Name:minutes)
                </span>
                <textarea
                  value={servicesText}
                  onChange={(e) => setServicesText(e.target.value)}
                  rows={4}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 font-mono text-xs"
                />
              </label>
              <p className="text-xs text-text-muted">
                Reminders sent via WhatsApp + SMS · appointments sync to Google Calendar
              </p>
              <Btn onClick={() => saveSettings.mutate()} disabled={saveSettings.isPending}>
                {saveSettings.isPending ? "Saving…" : "Save settings"}
              </Btn>
            </div>
          )}
        </Panel>
      )}
    </div>
  );
}
