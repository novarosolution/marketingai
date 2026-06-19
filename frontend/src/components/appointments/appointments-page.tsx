"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { Appointment, AvailabilitySettings, Paginated } from "@/lib/types";
import { RunPageShell } from "@/components/run/run-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { Badge } from "@/components/ui/badge";
import { useConfirm } from "@/components/ui/modal";
import { cn } from "@/lib/cn";

const TABS = ["Calendar", "Availability"] as const;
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
  const confirm = useConfirm();

  const [tab, setTab] = useState<(typeof TABS)[number]>("Calendar");
  const [weekStart, setWeekStart] = useState(() => startOfWeek(new Date()));

  const range = useMemo(() => {
    const from = weekStart;
    const to = addDays(from, 7);
    return { from: from.toISOString(), to: to.toISOString() };
  }, [weekStart]);

  const appointmentsQ = useQuery({
    queryKey: ["appointments", clientId, range.from],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Appointment>>("/appointments", {
        params: { clientId, pageSize: 200, from: range.from, to: range.to },
      });
      return data.items.filter((a) => a.status !== "cancelled");
    },
    enabled: !!clientId && tab === "Calendar",
  });

  const settingsQ = useQuery({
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
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [slotDuration, setSlotDuration] = useState(30);
  const [bufferMinutes, setBufferMinutes] = useState(0);
  const [enabled, setEnabled] = useState(true);
  const [servicesText, setServicesText] = useState("");

  useEffect(() => {
    if (settingsQ.data) {
      const s = settingsQ.data;
      setSlug(s.bookingSlug);
      setReminderHours(s.reminderHoursBefore);
      setTimezone(s.timezone || "Asia/Kolkata");
      setSlotDuration(s.slotDurationMinutes);
      setBufferMinutes(s.bufferMinutes);
      setEnabled(s.enabled);
      setServicesText(s.services.map((svc) => `${svc.name}:${svc.durationMinutes}`).join("\n"));
    }
  }, [settingsQ.data]);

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
          timezone,
          slotDurationMinutes: slotDuration,
          bufferMinutes,
          enabled,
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
    for (const a of appointmentsQ.data || []) {
      const key = new Date(a.start).toDateString();
      if (map.has(key)) map.get(key)!.push(a);
    }
    return map;
  }, [appointmentsQ.data, weekStart]);

  const remindersSent = (appointmentsQ.data ?? []).filter((a) => a.reminderSent).length;
  const remindersPending = (appointmentsQ.data ?? []).filter((a) => !a.reminderSent).length;

  const handleCancel = async (a: Appointment) => {
    const ok = await confirm({
      title: "Cancel appointment?",
      message: `Cancel ${a.service} with ${a.contactName || "guest"}? Reminders will stop.`,
      confirmLabel: "Cancel booking",
    });
    if (ok) cancelAppt.mutate(a._id);
  };

  const bookUrl =
    typeof window !== "undefined" && settingsQ.data?.bookingSlug
      ? `${window.location.origin}/book/${settingsQ.data.bookingSlug}`
      : "";

  return (
    <RunPageShell
      testId="appointments-page"
      title="Appointments"
      subtitle="Calendar, availability, booking management, and reminder status"
      action={
        bookUrl ? (
          <a href={bookUrl} target="_blank" rel="noreferrer" className="text-sm text-accent-cyan">
            Public booking page →
          </a>
        ) : undefined
      }
      toolbar={
        <div className="inline-flex rounded-full border border-border-hairline bg-navy-deep/60 p-0.5">
          {TABS.map((t) => (
            <button
              key={t}
              type="button"
              data-testid={`appointments-tab-${t.toLowerCase()}`}
              onClick={() => setTab(t)}
              className={cn(
                "interactive rounded-full px-3 py-1.5 type-caption",
                tab === t ? "bg-accent-royal/20 text-text-primary" : "text-text-muted"
              )}
            >
              {t}
            </button>
          ))}
        </div>
      }
    >
      <div className="grid gap-4 sm:grid-cols-3">
        <Panel title="This week">
          <p className="font-heading text-3xl font-bold text-accent-cyan">
            {appointmentsQ.data?.length ?? "—"}
          </p>
          <p className="type-caption text-text-muted">Scheduled bookings</p>
        </Panel>
        <Panel title="Reminders sent">
          <p className="font-heading text-3xl font-bold text-status-green">{remindersSent}</p>
          <p className="type-caption text-text-muted">WhatsApp + SMS delivered</p>
        </Panel>
        <Panel title="Reminders pending">
          <p className="font-heading text-3xl font-bold text-status-amber">{remindersPending}</p>
          <p className="type-caption text-text-muted">Within {reminderHours}h window</p>
        </Panel>
      </div>

      {tab === "Calendar" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between gap-2">
            <Btn variant="ghost" onClick={() => setWeekStart(addDays(weekStart, -7))}>
              ← Prev
            </Btn>
            <p className="type-body text-text-muted">
              {weekStart.toLocaleDateString()} – {addDays(weekStart, 6).toLocaleDateString()}
            </p>
            <Btn variant="ghost" onClick={() => setWeekStart(addDays(weekStart, 7))}>
              Next →
            </Btn>
          </div>

          {appointmentsQ.isLoading ? null : appointmentsQ.isError ? (
            <QueryError onRetry={() => appointmentsQ.refetch()} />
          ) : !appointmentsQ.data?.length ? (
            <EmptyState title="No appointments" description="Share your booking page to accept bookings." />
          ) : (
            <div className="grid gap-3 md:grid-cols-7" data-testid="appointments-calendar">
              {DAY_LABELS.map((label, i) => {
                const day = addDays(weekStart, i);
                const items = byDay.get(day.toDateString()) || [];
                return (
                  <div
                    key={label}
                    className="rounded-card border border-border-hairline bg-navy-deep/40 p-2 min-h-[120px]"
                  >
                    <p className="type-caption font-medium text-text-muted mb-2">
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
                          <div className="flex items-center justify-between mt-0.5">
                            <Badge variant={a.reminderSent ? "success" : "warning"} size="sm">
                              {a.reminderSent ? "Reminded" : "Pending"}
                            </Badge>
                            <button
                              type="button"
                              className="text-[10px] text-status-red"
                              onClick={() => handleCancel(a)}
                            >
                              Cancel
                            </button>
                          </div>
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

      {tab === "Availability" && (
        <Panel title="Availability & booking settings">
          {settingsQ.isLoading ? null : settingsQ.isError ? (
            <QueryError onRetry={() => settingsQ.refetch()} />
          ) : (
            <div className="space-y-4 text-sm max-w-lg">
              {bookUrl && (
                <div className="rounded-card border border-accent-royal/30 bg-accent-royal/5 p-3">
                  <p className="type-caption text-text-muted mb-1">Public booking page</p>
                  <a href={bookUrl} target="_blank" rel="noreferrer" className="text-accent-cyan break-all">
                    {bookUrl}
                  </a>
                </div>
              )}
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />
                <span>Accept online bookings</span>
              </label>
              <label className="block">
                <span className="type-caption text-text-muted">Booking slug (/book/…)</span>
                <input
                  value={slug}
                  onChange={(e) => setSlug(e.target.value)}
                  data-testid="appointments-slug"
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
                />
              </label>
              <label className="block">
                <span className="type-caption text-text-muted">Timezone</span>
                <input
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
                />
              </label>
              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="type-caption text-text-muted">Slot duration (min)</span>
                  <input
                    type="number"
                    value={slotDuration}
                    onChange={(e) => setSlotDuration(Number(e.target.value))}
                    className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
                  />
                </label>
                <label className="block">
                  <span className="type-caption text-text-muted">Buffer (min)</span>
                  <input
                    type="number"
                    value={bufferMinutes}
                    onChange={(e) => setBufferMinutes(Number(e.target.value))}
                    className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
                  />
                </label>
              </div>
              <label className="block">
                <span className="type-caption text-text-muted">Reminder hours before</span>
                <input
                  type="number"
                  value={reminderHours}
                  onChange={(e) => setReminderHours(Number(e.target.value))}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
                />
              </label>
              <label className="block">
                <span className="type-caption text-text-muted">Services (one per line: Name:minutes)</span>
                <textarea
                  value={servicesText}
                  onChange={(e) => setServicesText(e.target.value)}
                  rows={4}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 font-mono text-xs"
                />
              </label>
              <p className="type-caption text-text-muted">
                Reminders via WhatsApp + SMS · syncs to Google Calendar when connected
              </p>
              <Btn
                data-testid="appointments-save-settings"
                onClick={() => saveSettings.mutate()}
                disabled={saveSettings.isPending}
              >
                {saveSettings.isPending ? "Saving…" : "Save settings"}
              </Btn>
            </div>
          )}
        </Panel>
      )}
    </RunPageShell>
  );
}
