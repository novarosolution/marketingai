"use client";

import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useAuth } from "@/contexts/auth-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { staticQueryOptions } from "@/lib/query-config";
import type {
  AuditLogEntry,
  IntegrationHubItem,
  NotificationPrefs,
  Paginated,
  User,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { cn } from "@/lib/cn";

const TABS = [
  { id: "integrations", label: "Integrations" },
  { id: "team", label: "Team" },
  { id: "notifications", label: "Notifications" },
  { id: "api-keys", label: "API keys" },
  { id: "audit", label: "Audit log" },
] as const;

type TabId = (typeof TABS)[number]["id"];

const STATUS_COLOR: Record<string, string> = {
  connected: "text-status-green",
  configured: "text-status-green",
  disconnected: "text-text-muted",
  error: "text-status-red",
  pending: "text-status-amber",
};

export function SettingsPage() {
  const searchParams = useSearchParams();
  const initialTab = (searchParams.get("tab") as TabId) || "integrations";
  const [tab, setTab] = useState<TabId>(initialTab);
  const { clientId } = useClient();
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const isFounder = user?.role === "founder";
  const isManager = user?.role === "founder" || user?.role === "manager";

  const { data: hub, isLoading: hubLoading } = useQuery({
    queryKey: ["integrations-hub", clientId],
    queryFn: async () => {
      const { data } = await api.get<IntegrationHubItem[]>("/integrations/hub", {
        params: clientId ? { clientId } : {},
      });
      return data;
    },
    ...staticQueryOptions,
  });

  const sync = useMutation({
    mutationFn: async () => {
      await api.post("/integrations/sync");
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integrations-hub"] });
      toast("Sync started", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const disconnect = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/integrations/${id}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integrations-hub"] });
      toast("Disconnected", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const connect = useCallback(
    (url: string | null | undefined) => {
      if (!url) {
        toast("Select a client first for OAuth integrations", "error");
        return;
      }
      window.location.href = url;
    },
    [toast]
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-2 border-b border-border-hairline pb-3">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={cn(
              "rounded-card px-3 py-1.5 text-sm transition-colors",
              tab === t.id
                ? "bg-accent-royal/20 text-text-primary font-medium"
                : "text-text-muted hover:text-text-secondary"
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "integrations" && (
        <Panel title="Integrations hub" subtitle="Connect platforms — tokens stored encrypted server-side">
          {!clientId && (
            <p className="text-sm text-text-muted mb-4">
              Select a client to connect OAuth integrations (Meta, Google Ads, GA4).
            </p>
          )}
          <div className="mb-4 flex gap-2">
            <Btn variant="ghost" disabled={sync.isPending} onClick={() => sync.mutate()}>
              Sync all
            </Btn>
          </div>
          {hubLoading ? (
            <p className="text-sm text-text-muted">Loading…</p>
          ) : !hub?.length ? (
            <EmptyState title="No integrations" description="Connect a provider to get started." />
          ) : (
            <ul className="space-y-2">
              {hub.map((item) => (
                <li
                  key={item.kind}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-border-hairline bg-navy-deep/40 px-4 py-3"
                >
                  <div>
                    <p className="font-medium text-sm">{item.label}</p>
                    <p className={cn("text-xs capitalize", STATUS_COLOR[item.status] || "")}>
                      {item.status}
                      {item.lastSyncedAt &&
                        ` · synced ${new Date(item.lastSyncedAt).toLocaleString()}`}
                    </p>
                    {item.detail && (
                      <p className="text-xs text-text-muted mt-0.5">{item.detail}</p>
                    )}
                  </div>
                  <div className="flex gap-2">
                    {item.connectUrl && (
                      <Btn variant="ghost" className="text-xs" onClick={() => connect(item.connectUrl)}>
                        Connect
                      </Btn>
                    )}
                    {item.disconnectUrl && item.integrationId && (
                      <Btn
                        variant="ghost"
                        className="text-xs text-status-red"
                        onClick={() => disconnect.mutate(item.integrationId!)}
                      >
                        Disconnect
                      </Btn>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      )}

      {tab === "team" && isFounder && <TeamPanel />}
      {tab === "team" && !isFounder && (
        <EmptyState title="Founders only" description="Team management requires founder role." />
      )}

      {tab === "notifications" && <NotificationsPanel />}

      {tab === "api-keys" && isFounder && <ApiKeysPanel />}
      {tab === "api-keys" && !isFounder && (
        <EmptyState title="Founders only" description="API keys can only be managed by founders." />
      )}

      {tab === "audit" && isManager && <AuditPanel clientId={clientId} />}
      {tab === "audit" && !isManager && (
        <EmptyState title="Managers only" description="Audit log requires manager role or higher." />
      )}
    </div>
  );
}

function TeamPanel() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [invite, setInvite] = useState({
    name: "",
    email: "",
    password: "",
    role: "member",
  });

  const { data: team } = useQuery({
    queryKey: ["settings-team"],
    queryFn: async () => {
      const { data } = await api.get<User[]>("/settings/team");
      return data;
    },
  });

  const sendInvite = useMutation({
    mutationFn: async () => {
      await api.post("/settings/team/invite", invite);
    },
    onSuccess: () => {
      setInvite({ name: "", email: "", password: "", role: "member" });
      queryClient.invalidateQueries({ queryKey: ["settings-team"] });
      toast("Team member added", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const updateRole = useMutation({
    mutationFn: async ({ id, role }: { id: string; role: string }) => {
      await api.patch(`/settings/team/${id}`, { role });
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["settings-team"] }),
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  return (
    <Panel title="Team & RBAC">
      <ul className="space-y-2 mb-6">
        {team?.map((m) => (
          <li
            key={m._id}
            className="flex flex-wrap items-center justify-between gap-2 rounded-card border border-border-hairline px-3 py-2 text-sm"
          >
            <div>
              <p className="font-medium">{m.name}</p>
              <p className="text-xs text-text-muted">{m.email}</p>
            </div>
            <select
              value={m.role}
              className="rounded-card border border-border-hairline bg-navy-deep/60 px-2 py-1 text-xs"
              onChange={(e) => updateRole.mutate({ id: m._id, role: e.target.value })}
            >
              <option value="member">Member</option>
              <option value="manager">Manager</option>
              <option value="founder">Founder</option>
            </select>
          </li>
        ))}
      </ul>
      <div className="border-t border-border-hairline pt-4 space-y-2">
        <p className="text-sm font-medium">Invite member</p>
        <input
          placeholder="Name"
          value={invite.name}
          onChange={(e) => setInvite({ ...invite, name: e.target.value })}
          className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
        />
        <input
          placeholder="Email"
          type="email"
          value={invite.email}
          onChange={(e) => setInvite({ ...invite, email: e.target.value })}
          className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
        />
        <input
          placeholder="Temporary password"
          type="password"
          value={invite.password}
          onChange={(e) => setInvite({ ...invite, password: e.target.value })}
          className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
        />
        <Btn
          disabled={!invite.name || !invite.email || invite.password.length < 8 || sendInvite.isPending}
          onClick={() => sendInvite.mutate()}
        >
          Add member
        </Btn>
      </div>
    </Panel>
  );
}

function NotificationsPanel() {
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
    onSuccess: () => toast("Preferences saved", "success"),
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (isLoading || !prefs) return <p className="text-sm text-text-muted">Loading…</p>;

  const toggles: { key: keyof NotificationPrefs; label: string }[] = [
    { key: "emailMentions", label: "Email on @mentions" },
    { key: "emailTasks", label: "Email on task assignments" },
    { key: "emailBriefing", label: "Email daily AI briefing" },
    { key: "emailApprovals", label: "Email on approval requests" },
    { key: "inAppAll", label: "In-app notifications" },
    { key: "digestDaily", label: "Daily digest email" },
  ];

  return (
    <Panel title="Notification preferences">
      <ul className="space-y-3">
        {toggles.map(({ key, label }) => (
          <li key={key} className="flex items-center justify-between text-sm">
            <span>{label}</span>
            <input
              type="checkbox"
              checked={!!prefs[key]}
              onChange={(e) => setPrefs({ ...prefs, [key]: e.target.checked })}
            />
          </li>
        ))}
      </ul>
      <Btn className="mt-4" onClick={() => save.mutate()} disabled={save.isPending}>
        Save preferences
      </Btn>
    </Panel>
  );
}

function ApiKeysPanel() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [createdKey, setCreatedKey] = useState<string | null>(null);

  const { data: keys } = useQuery({
    queryKey: ["api-keys"],
    queryFn: async () => {
      const { data } = await api.get<{ _id: string; name: string; keyPrefix: string; createdAt: string }[]>(
        "/settings/api-keys"
      );
      return data;
    },
  });

  const create = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ key: string }>("/settings/api-keys", { name });
      return data.key;
    },
    onSuccess: (key) => {
      setCreatedKey(key);
      setName("");
      queryClient.invalidateQueries({ queryKey: ["api-keys"] });
      toast("API key created — copy it now", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const revoke = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/settings/api-keys/${id}`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["api-keys"] }),
  });

  return (
    <Panel title="API keys" subtitle="Keys are stored hashed — shown once on create">
      {createdKey && (
        <div className="mb-4 rounded-card border border-accent-cyan/40 bg-accent-cyan/5 p-3 text-xs font-mono break-all">
          {createdKey}
        </div>
      )}
      <div className="flex gap-2 mb-4">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Key name"
          className="flex-1 rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
        />
        <Btn disabled={!name.trim() || create.isPending} onClick={() => create.mutate()}>
          Create
        </Btn>
      </div>
      <ul className="space-y-2">
        {keys?.map((k) => (
          <li
            key={k._id}
            className="flex items-center justify-between rounded-card border border-border-hairline px-3 py-2 text-sm"
          >
            <span>
              {k.name} <span className="text-text-muted">({k.keyPrefix}…)</span>
            </span>
            <Btn variant="ghost" className="text-xs text-status-red" onClick={() => revoke.mutate(k._id)}>
              Revoke
            </Btn>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function AuditPanel({ clientId }: { clientId: string | null }) {
  const { data, isLoading } = useQuery({
    queryKey: ["audit-logs", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<AuditLogEntry>>("/audit-logs", {
        params: { clientId: clientId || undefined, pageSize: 50 },
      });
      return data.items;
    },
  });

  return (
    <Panel title="Audit log" subtitle="Who did what, when — all write actions">
      {isLoading ? (
        <p className="text-sm text-text-muted">Loading…</p>
      ) : !data?.length ? (
        <EmptyState title="No entries" description="Write actions will appear here." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-text-muted border-b border-border-hairline">
                <th className="py-2 pr-3">When</th>
                <th className="py-2 pr-3">Who</th>
                <th className="py-2 pr-3">Action</th>
                <th className="py-2 pr-3">Resource</th>
                <th className="py-2">Client</th>
              </tr>
            </thead>
            <tbody>
              {data.map((row) => (
                <tr key={row._id} className="border-b border-border-hairline/50">
                  <td className="py-2 pr-3 whitespace-nowrap">
                    {new Date(row.at).toLocaleString()}
                  </td>
                  <td className="py-2 pr-3">{row.userName || "—"}</td>
                  <td className="py-2 pr-3 capitalize">{row.action}</td>
                  <td className="py-2 pr-3">
                    {row.resource}
                    {row.resourceId ? ` #${row.resourceId.slice(-6)}` : ""}
                  </td>
                  <td className="py-2">{row.clientId ? row.clientId.slice(-6) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}
