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
  AIDemoResult,
  AIFeatureModeEntry,
  AIProviderStatus,
  AISettings,
  AIUsageSummary,
  AuditLogEntry,
  BrainStats,
  BrainAcceptanceRate,
  IntegrationHubItem,
  Paginated,
  User,
  CascadeMode,
  AITonePreset,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { cn } from "@/lib/cn";
import { EmptyState } from "@/components/ui/empty-state";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { QueryError } from "@/components/ui/query-error";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { RunPageShell } from "@/components/run/run-page-shell";
import { useConfirm } from "@/components/ui/modal";
import { BrandingSettingsPanel } from "@/components/settings/branding-settings-panel";
import { AppearanceSettingsPanel } from "@/components/settings/appearance-settings-panel";
import { NotificationsSettingsPanel } from "@/components/settings/notifications-settings-panel";
import { AiPromptSettingsPanel } from "@/components/settings/ai-prompt-settings-panel";
import { AiGuardrailsSettingsPanel } from "@/components/settings/ai-guardrails-settings-panel";

const TABS = [
  { id: "appearance", label: "Appearance" },
  { id: "integrations", label: "Integrations" },
  { id: "branding", label: "Branding" },
  { id: "ai", label: "AI models" },
  { id: "team", label: "Team" },
  { id: "notifications", label: "Notifications" },
  { id: "api-keys", label: "API keys" },
  { id: "webhooks", label: "Webhooks" },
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

const MODE_OPTIONS: { value: CascadeMode; label: string }[] = [
  { value: "draft+finalize", label: "Free draft → Claude polish" },
  { value: "free-only", label: "Free model only" },
  { value: "claude-only", label: "Claude only" },
];

const CATEGORY_LABELS: Record<string, string> = {
  content: "Content & copy",
  crm: "CRM & summaries",
  strategy: "Strategy & high-stakes",
  utility: "Utilities (translate, transcribe, extract)",
  image: "Image generation",
};

const MODE_COLOR: Record<CascadeMode, string> = {
  "draft+finalize": "text-accent-cyan",
  "free-only": "text-status-green",
  "claude-only": "text-accent-royal",
};

export function SettingsPage() {
  const searchParams = useSearchParams();
  const initialTab = (searchParams.get("tab") as TabId) || "appearance";
  const [tab, setTab] = useState<TabId>(initialTab);
  const [integrationSearch, setIntegrationSearch] = useState("");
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

  const filteredHub = hub?.filter(
    (item) =>
      !integrationSearch.trim() ||
      item.label.toLowerCase().includes(integrationSearch.toLowerCase()) ||
      item.kind.toLowerCase().includes(integrationSearch.toLowerCase()) ||
      item.status.includes(integrationSearch.toLowerCase())
  );

  return (
    <RunPageShell
      testId="settings-page"
      title="Settings"
      subtitle="Integrations, AI routing, branding, team RBAC, API keys, webhooks, and audit logs"
      requireClient={false}
      toolbar={
        <div className="flex flex-col gap-3 lg:flex-row lg:flex-wrap lg:items-center">
          <div className="flex flex-wrap gap-2 border-b border-border-hairline pb-0 lg:border-0 lg:pb-0">
            {TABS.map((t) => (
              <button
                key={t.id}
                type="button"
                data-testid={`settings-tab-${t.id}`}
                onClick={() => setTab(t.id)}
                className={cn(
                  "rounded-full px-3 py-1.5 type-caption transition-colors",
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
            <ListToolbar
              search={integrationSearch}
              onSearchChange={setIntegrationSearch}
              searchPlaceholder="Search integrations…"
            />
          )}
        </div>
      }
    >

      {tab === "appearance" && <AppearanceSettingsPanel />}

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
          ) : !hubLoading && !hub?.length ? (
            <ModuleEmptyState preset="integrations-empty" />
          ) : !filteredHub?.length ? (
            <EmptyState title="No matches" description="Try a different search term." />
          ) : (
            <ul className="space-y-2">
              {filteredHub!.map((item) => (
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

      {tab === "branding" && isFounder && <BrandingSettingsPanel />}
      {tab === "branding" && !isFounder && (
        <EmptyState title="Founders only" description="White-label branding can only be managed by founders." />
      )}

      {tab === "ai" && isManager && <AISettingsPanel />}
      {tab === "ai" && !isManager && (
        <EmptyState title="Managers only" description="AI model settings require manager role or higher." />
      )}

      {tab === "team" && isFounder && <TeamPanel />}
      {tab === "team" && !isFounder && (
        <EmptyState title="Founders only" description="Team management requires founder role." />
      )}

      {tab === "notifications" && <NotificationsSettingsPanel />}

      {tab === "api-keys" && isFounder && <ApiKeysPanel />}
      {tab === "api-keys" && !isFounder && (
        <EmptyState title="Founders only" description="API keys can only be managed by founders." />
      )}

      {tab === "webhooks" && isManager && <WebhooksPanel />}
      {tab === "webhooks" && !isManager && (
        <EmptyState title="Managers only" description="Webhook configuration requires manager role or higher." />
      )}

      {tab === "audit" && isManager && <AuditPanel clientId={clientId} />}
      {tab === "audit" && !isManager && (
        <EmptyState title="Managers only" description="Audit log requires manager role or higher." />
      )}
    </RunPageShell>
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
        <select
          value={invite.role}
          onChange={(e) =>
            setInvite({ ...invite, role: e.target.value as "member" | "manager" | "founder" })
          }
          className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
        >
          <option value="member">Member</option>
          <option value="manager">Manager</option>
          <option value="founder">Founder</option>
        </select>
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

function AISettingsPanel() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [budget, setBudget] = useState<number | null>(null);
  const [threshold, setThreshold] = useState<number | null>(null);
  const [aiTone, setAiTone] = useState<AITonePreset>("balanced");
  const [featureModes, setFeatureModes] = useState<Record<string, CascadeMode>>({});
  const [demo, setDemo] = useState<AIDemoResult | null>(null);

  const { data: featureMap, isLoading: mapLoading } = useQuery({
    queryKey: ["ai-feature-map"],
    queryFn: async () => {
      const { data } = await api.get<AIFeatureModeEntry[]>("/settings/ai/features");
      return data;
    },
  });

  const { data: settings, isLoading: settingsLoading } = useQuery({
    queryKey: ["ai-settings"],
    queryFn: async () => {
      const { data } = await api.get<AISettings>("/settings/ai");
      return data;
    },
  });

  const { data: usage } = useQuery({
    queryKey: ["ai-usage"],
    queryFn: async () => {
      const { data } = await api.get<AIUsageSummary>("/settings/ai/usage");
      return data;
    },
  });

  const { data: brainStats } = useQuery({
    queryKey: ["brain-stats"],
    queryFn: async () => {
      const { data } = await api.get<BrainStats>("/brain/stats");
      return data;
    },
  });

  const { data: acceptanceRates } = useQuery({
    queryKey: ["brain-acceptance-rates"],
    queryFn: async () => {
      const { data } = await api.get<{ items: BrainAcceptanceRate[] }>("/brain/acceptance-rates");
      return data.items;
    },
  });

  const { data: providers } = useQuery({
    queryKey: ["ai-providers"],
    queryFn: async () => {
      const { data } = await api.get<AIProviderStatus[]>("/settings/ai/providers");
      return data;
    },
  });

  useEffect(() => {
    if (settings) {
      setBudget(settings.monthlyClaudeTokenBudget);
      setThreshold(settings.budgetPrefersFreeThresholdPct);
      setAiTone(settings.aiTone ?? "balanced");
      setFeatureModes(settings.featureModes || {});
    }
  }, [settings]);

  useEffect(() => {
    if (!featureMap?.length) return;
    setFeatureModes((prev) => {
      const modes: Record<string, CascadeMode> = {};
      for (const row of featureMap) {
        modes[row.key] = prev[row.key] ?? row.assignedMode;
      }
      return modes;
    });
  }, [featureMap]);

  const save = useMutation({
    mutationFn: async () => {
      await api.put("/settings/ai", {
        monthlyClaudeTokenBudget: budget,
        budgetPrefersFreeThresholdPct: threshold,
        aiTone,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["ai-settings"] });
      toast("AI settings saved", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const saveModes = useMutation({
    mutationFn: async () => {
      await api.put("/settings/ai", { featureModes });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["ai-settings"] });
      queryClient.invalidateQueries({ queryKey: ["ai-feature-map"] });
      toast("Feature routing saved", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const runDemo = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<AIDemoResult>("/settings/ai/demo-draft-finalize");
      return data;
    },
    onSuccess: (data) => {
      setDemo(data);
      queryClient.invalidateQueries({ queryKey: ["ai-usage"] });
      toast("Draft+finalize demo complete", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (settingsLoading || budget === null || threshold === null) {
    return <p className="text-sm text-text-muted">Loading AI settings…</p>;
  }

  const budgetPct = usage?.budgetUsedPct ?? 0;
  const budgetColor =
    budgetPct >= threshold ? "text-status-amber" : "text-status-green";

  return (
    <div className="space-y-6">
      <Panel
        title="Multi-model cascade"
        subtitle="Free models draft routine work; Claude finalizes content and handles high-stakes tasks. AI proposes — humans approve."
      >
        <div className="grid gap-4 sm:grid-cols-2 mb-4">
          <label className="text-sm space-y-1">
            <span className="text-text-muted">Monthly Claude token budget</span>
            <input
              type="number"
              min={10000}
              step={10000}
              value={budget}
              onChange={(e) => setBudget(Number(e.target.value))}
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
            />
          </label>
          <label className="text-sm space-y-1">
            <span className="text-text-muted">Prefer free models above (%)</span>
            <input
              type="number"
              min={50}
              max={100}
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
            />
          </label>
          <label className="text-sm space-y-1 sm:col-span-2">
            <span className="text-text-muted">Novaro AI tone (how the assistant talks to you)</span>
            <select
              value={aiTone}
              onChange={(e) => setAiTone(e.target.value as AITonePreset)}
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
              data-testid="ai-tone-select"
            >
              <option value="balanced">Balanced — confident and clear</option>
              <option value="sharp">Sharp — direct and terse</option>
              <option value="warm">Warm — encouraging and collaborative</option>
              <option value="formal">Formal — polished professional</option>
            </select>
            <p className="text-xs text-text-muted mt-1">
              Client-facing copy still uses each client&apos;s brand voice — this setting only shapes how Novaro AI speaks to your team.
            </p>
          </label>
        </div>
        <Btn onClick={() => save.mutate()} disabled={save.isPending}>
          Save budget settings
        </Btn>
      </Panel>

      <Panel title="Provider status" subtitle="LIVE = key configured (Pollinations is always keyless)">
        {!providers?.length ? (
          <p className="text-sm text-text-muted">No providers registered.</p>
        ) : (
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-text-muted border-b border-border-hairline">
                <th className="py-2 pr-3">Provider</th>
                <th className="py-2 pr-3">Type</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {providers.map((p) => (
                <tr key={`${p.provider}-${p.type}`} className="border-b border-border-hairline/50">
                  <td className="py-2 pr-3 capitalize">{p.provider}</td>
                  <td className="py-2 pr-3">{p.type}</td>
                  <td
                    className={cn(
                      "py-2 capitalize",
                      p.status === "LIVE" ? "text-status-green" : "text-text-muted"
                    )}
                  >
                    {p.status}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>

      {brainStats && (
        <Panel
          title="Novaro Brain"
          subtitle="Answers from stored knowledge — reduces external AI calls over time"
        >
          <div className="grid gap-3 sm:grid-cols-3 text-sm mb-3">
            <div>
              <p className="text-text-muted text-xs">Answered by Brain</p>
              <p className="font-medium text-status-green">{brainStats.brainPct.toFixed(1)}%</p>
            </div>
            <div>
              <p className="text-text-muted text-xs">External calls saved</p>
              <p className="font-medium">{brainStats.externalCallsSaved}</p>
            </div>
            <div>
              <p className="text-text-muted text-xs">Knowledge entries</p>
              <p className="font-medium">{brainStats.knowledgeEntries}</p>
            </div>
          </div>
          {(brainStats.avgAcceptanceRate != null || (acceptanceRates?.length ?? 0) > 0) && (
            <div className="mb-3 rounded-card border border-border-hairline bg-navy-deep/40 p-3 text-xs">
              <p className="font-medium text-text-secondary mb-2">Feedback loop · Auto routing</p>
              {brainStats.avgAcceptanceRate != null && (
                <p className="text-text-muted mb-2">
                  Team acceptance: {brainStats.avgAcceptanceRate.toFixed(1)}%
                  {brainStats.feedbackCount != null ? ` · ${brainStats.feedbackCount} signals` : ""}
                </p>
              )}
              {acceptanceRates && acceptanceRates.length > 0 && (
                <ul className="space-y-1">
                  {acceptanceRates.slice(0, 5).map((r) => (
                    <li key={`${r.feature}-${r.provider}`} className="flex justify-between gap-2">
                      <span className="text-text-secondary truncate">{r.feature} · {r.provider}</span>
                      <span className="text-status-green">{(r.acceptanceRate * 100).toFixed(0)}%</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
          <a href="/brain" className="text-xs text-accent-cyan hover:underline">
            Open Brain admin →
          </a>
        </Panel>
      )}

      <AiPromptSettingsPanel />

      <AiGuardrailsSettingsPanel />

      {usage && (
        <Panel title={`Usage — ${usage.month}`} subtitle="Token/credit tracking for cost savings">
          <div className="grid gap-3 sm:grid-cols-3 text-sm mb-4">
            <div>
              <p className="text-text-muted text-xs">Claude tokens</p>
              <p className="font-medium">{usage.claudeTokens.toLocaleString()}</p>
            </div>
            <div>
              <p className="text-text-muted text-xs">Free model tokens</p>
              <p className="font-medium">{usage.freeTokens.toLocaleString()}</p>
            </div>
            <div>
              <p className="text-text-muted text-xs">Est. savings</p>
              <p className="font-medium">₹{usage.estimatedSavingsInr.toFixed(2)}</p>
            </div>
          </div>
          <p className={cn("text-sm mb-3", budgetColor)}>
            Budget used: {budgetPct.toFixed(1)}% of {usage.monthlyClaudeTokenBudget.toLocaleString()} tokens
          </p>
          {usage.byProvider.length > 0 && (
            <ul className="text-xs space-y-1 text-text-secondary">
              {usage.byProvider.map((r) => (
                <li key={r.provider}>
                  {r.provider}: {r.calls} calls · {r.tokens.toLocaleString()} tokens
                </li>
              ))}
            </ul>
          )}
        </Panel>
      )}

      <Panel
        title="Draft + finalize demo"
        subtitle="Free model drafts → Claude polishes with brand voice (email feature mode)"
      >
        <Btn variant="ghost" disabled={runDemo.isPending} onClick={() => runDemo.mutate()}>
          {runDemo.isPending ? "Running…" : "Run email draft+finalize example"}
        </Btn>
        {demo && (
          <div className="mt-4 space-y-3 text-sm">
            <p className="text-xs text-status-amber">{demo.safetyNote}</p>
            <div className="rounded-card border border-border-hairline bg-navy-deep/40 p-3 whitespace-pre-wrap">
              {demo.output}
            </div>
            <div className="text-xs text-text-muted space-y-1">
              <p>
                Mode: <span className="text-text-secondary">{demo.trace.mode}</span>
                {demo.trace.draftProvider && (
                  <> · Draft: {demo.trace.draftProvider}</>
                )}
                {demo.trace.finalProvider && (
                  <> · Final: {demo.trace.finalProvider}</>
                )}
                {demo.trace.cached && <> · (cached)</>}
              </p>
              {demo.contextUsed?.brandName && (
                <p>Client context: {demo.contextUsed.brandName}</p>
              )}
            </div>
          </div>
        )}
      </Panel>

      {featureMap && featureMap.length > 0 && (
        <Panel
          title="AI feature routing map"
          subtitle="Every AI task in Novaro — assigned cascade mode and model tier"
        >
          {mapLoading ? (
            <p className="text-sm text-text-muted">Loading feature map…</p>
          ) : (
            <div className="space-y-6">
              {(["content", "crm", "strategy", "utility", "image"] as const).map((cat) => {
                const rows = featureMap.filter((r) => r.category === cat);
                if (!rows.length) return null;
                return (
                  <div key={cat}>
                    <h3 className="text-sm font-medium mb-2">
                      {CATEGORY_LABELS[cat] || cat}
                    </h3>
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs">
                        <thead>
                          <tr className="text-left text-text-muted border-b border-border-hairline">
                            <th className="py-2 pr-3">Feature</th>
                            <th className="py-2 pr-3">Endpoint</th>
                            <th className="py-2 pr-3">Default</th>
                            <th className="py-2">Assigned mode</th>
                          </tr>
                        </thead>
                        <tbody>
                          {rows.map((row) => {
                            const mode = featureModes[row.key] ?? row.assignedMode;
                            return (
                              <tr
                                key={row.key}
                                className="border-b border-border-hairline/50"
                              >
                                <td className="py-2 pr-3">
                                  <p className="font-medium text-text-primary">{row.label}</p>
                                  <p className="text-text-muted font-mono">{row.key}</p>
                                </td>
                                <td className="py-2 pr-3 text-text-muted font-mono">
                                  {row.endpoint || "—"}
                                </td>
                                <td className="py-2 pr-3 text-text-muted">{row.defaultMode}</td>
                                <td className="py-2">
                                  <select
                                    value={mode}
                                    className={cn(
                                      "rounded-card border border-border-hairline bg-navy-deep/60 px-2 py-1 text-xs",
                                      MODE_COLOR[mode]
                                    )}
                                    onChange={(e) =>
                                      setFeatureModes({
                                        ...featureModes,
                                        [row.key]: e.target.value as CascadeMode,
                                      })
                                    }
                                  >
                                    {MODE_OPTIONS.map((o) => (
                                      <option key={o.value} value={o.value}>
                                        {o.label}
                                      </option>
                                    ))}
                                  </select>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  </div>
                );
              })}
              <Btn onClick={() => saveModes.mutate()} disabled={saveModes.isPending}>
                Save feature routing
              </Btn>
            </div>
          )}
        </Panel>
      )}
    </div>
  );
}

function WebhooksPanel() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["settings-webhooks"],
    queryFn: async () => {
      const { data: res } = await api.get<
        Array<{
          _id: string;
          name: string;
          url: string;
          events: string[];
          active: boolean;
          lastTriggeredAt?: string;
        }>
      >("/settings/webhooks");
      return res;
    },
  });

  const create = useMutation({
    mutationFn: async () => {
      await api.post("/settings/webhooks", { name, url, events: ["*"], active: true });
    },
    onSuccess: () => {
      setName("");
      setUrl("");
      queryClient.invalidateQueries({ queryKey: ["settings-webhooks"] });
      toast("Webhook created", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const remove = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/settings/webhooks/${id}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings-webhooks"] });
      toast("Webhook removed", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const handleDelete = async (id: string, hookName: string) => {
    const ok = await confirm({
      title: "Delete webhook?",
      message: `"${hookName}" will stop receiving events.`,
      confirmLabel: "Delete",
    });
    if (ok) remove.mutate(id);
  };

  return (
    <Panel title="Outbound webhooks" subtitle="HTTPS endpoints for Novaro event notifications">
      <div className="space-y-3 max-w-lg mb-6">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Webhook name"
          className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
        />
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://your-server.com/webhooks/novaro"
          className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
        />
        <Btn onClick={() => create.mutate()} disabled={!name.trim() || !url.startsWith("https://") || create.isPending}>
          Add webhook
        </Btn>
      </div>
      {isLoading ? (
        <p className="text-sm text-text-muted">Loading…</p>
      ) : isError ? (
        <QueryError onRetry={() => refetch()} />
      ) : !data?.length ? (
        <EmptyState title="No webhooks" description="Add an HTTPS endpoint to receive event payloads." />
      ) : (
        <ul className="space-y-2">
          {data.map((hook) => (
            <li
              key={hook._id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 text-sm"
            >
              <div>
                <p className="font-medium">{hook.name}</p>
                <p className="type-caption text-text-muted break-all">{hook.url}</p>
                <p className={cn("type-caption capitalize mt-0.5", hook.active ? "text-status-green" : "text-text-muted")}>
                  {hook.active ? "Active" : "Inactive"}
                  {hook.lastTriggeredAt && ` · last ${new Date(hook.lastTriggeredAt).toLocaleString()}`}
                </p>
              </div>
              <Btn variant="ghost" onClick={() => handleDelete(hook._id, hook.name)}>
                Delete
              </Btn>
            </li>
          ))}
        </ul>
      )}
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
