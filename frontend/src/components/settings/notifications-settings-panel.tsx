"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { NotificationPrefs } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Toggle } from "@/components/ui/toggle";
import { subscribeToPush } from "@/lib/push-notifications";

type PrefRow = { key: keyof NotificationPrefs; label: string; description?: string };

const IN_APP_PREFS: PrefRow[] = [
  { key: "inAppAll", label: "All in-app notifications", description: "Master switch for the notification center" },
  { key: "inAppApprovals", label: "Approvals needed", description: "AI drafts and approval requests awaiting review" },
  { key: "inAppDealsAtRisk", label: "Deals at risk", description: "Stale pipeline and forecast alerts" },
  { key: "inAppMessages", label: "New messages", description: "WhatsApp and SMS inbox activity" },
  { key: "inAppReminders", label: "Reminders", description: "Appointments and due tasks" },
  { key: "inAppSystem", label: "System events", description: "Syncs, integrations, and platform updates" },
  { key: "inAppMentions", label: "Mentions & comments", description: "@mentions on tasks and records" },
  { key: "inAppTasks", label: "Task assignments", description: "When someone assigns you work" },
];

const EMAIL_PREFS: PrefRow[] = [
  { key: "emailApprovals", label: "Approval requests" },
  { key: "emailMentions", label: "@mentions" },
  { key: "emailTasks", label: "Task assignments" },
  { key: "emailBriefing", label: "Daily AI briefing" },
  { key: "digestDaily", label: "Daily digest email" },
];

const PUSH_PREFS: PrefRow[] = [
  { key: "pushEnabled", label: "Web push on this device", description: "Requires browser permission" },
  { key: "pushApprovals", label: "AI drafts awaiting approval" },
  { key: "pushDealsAtRisk", label: "Deals at risk" },
  { key: "pushMessages", label: "New messages" },
  { key: "pushAppointments", label: "Appointment reminders" },
  { key: "pushBriefing", label: "Morning briefing" },
];

export function NotificationsSettingsPanel() {
  const { toast } = useToast();
  const { data, isLoading } = useQuery({
    queryKey: ["notification-prefs"],
    queryFn: async () => {
      const { data } = await api.get<NotificationPrefs>("/settings/notifications");
      return data;
    },
  });
  const [prefs, setPrefs] = useState<NotificationPrefs | null>(null);

  useEffect(() => {
    if (data) setPrefs(data);
  }, [data]);

  const save = useMutation({
    mutationFn: async () => {
      await api.put("/settings/notifications", prefs);
    },
    onSuccess: () => toast("Notification preferences saved", "success"),
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (isLoading || !prefs) {
    return <p className="type-body text-text-muted">Loading preferences…</p>;
  }

  const setPref = (key: keyof NotificationPrefs, value: boolean) => {
    setPrefs((p) => (p ? { ...p, [key]: value } : p));
  };

  return (
    <div className="space-y-6" data-testid="notifications-settings">
      <Panel
        title="In-app"
        subtitle="Control what appears in the notification center bell"
      >
        <div className="space-y-2">
          {IN_APP_PREFS.map((row) => (
            <Toggle
              key={row.key}
              checked={prefs[row.key] !== false}
              onChange={(v) => setPref(row.key, v)}
              label={row.label}
              description={row.description}
            />
          ))}
        </div>
      </Panel>

      <Panel title="Email" subtitle="Messages sent to your account email">
        <div className="space-y-2">
          {EMAIL_PREFS.map((row) => (
            <Toggle
              key={row.key}
              checked={!!prefs[row.key]}
              onChange={(v) => setPref(row.key, v)}
              label={row.label}
            />
          ))}
        </div>
      </Panel>

      <Panel title="Push" subtitle="Browser notifications on mobile and desktop">
        <div className="space-y-2">
          {PUSH_PREFS.map((row) => (
            <Toggle
              key={row.key}
              checked={prefs[row.key] !== false}
              onChange={(v) => setPref(row.key, v)}
              label={row.label}
              description={row.description}
            />
          ))}
        </div>
        <Btn
          variant="ghost"
          className="mt-4"
          onClick={async () => {
            const ok = await subscribeToPush();
            toast(
              ok
                ? "Push enabled on this device"
                : "Could not enable push — check browser permissions",
              ok ? "success" : "error"
            );
          }}
        >
          Enable push on this device
        </Btn>
      </Panel>

      <Btn onClick={() => save.mutate()} disabled={save.isPending}>
        Save preferences
      </Btn>
    </div>
  );
}
