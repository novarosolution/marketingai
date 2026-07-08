"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { useAuth } from "@/contexts/auth-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { CommandCenterResponse } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Badge } from "@/components/ui/badge";
import { QueryError } from "@/components/ui/query-error";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { cn } from "@/lib/cn";
import { PullToRefresh } from "@/components/ui/pull-to-refresh";
import { AttentionItemMobile } from "@/components/command-center/attention-item-mobile";
import { cacheApiResponse, readCachedApiResponse, enqueueAction } from "@/lib/offline-queue";
import { useOnlineStatus } from "@/hooks/use-offline";

const KIND_ICONS: Record<string, string> = {
  proposal: "✨",
  deal_risk: "⚠️",
  invoice: "🧾",
  message: "💬",
  appointment: "📅",
  task: "✓",
  review: "⭐",
  opportunity: "📈",
};

function RagDot({ rag }: { rag: "green" | "amber" | "red" }) {
  return (
    <span
      className={cn(
        "inline-block h-2 w-2 rounded-full",
        rag === "green" && "bg-status-green",
        rag === "amber" && "bg-status-amber",
        rag === "red" && "bg-status-red"
      )}
    />
  );
}

export function CommandCenterPage() {
  const { user } = useAuth();
  const router = useRouter();
  const { toast } = useToast();
  const qc = useQueryClient();
  const [askInput, setAskInput] = useState("");
  const online = useOnlineStatus();

  const ccQ = useQuery({
    queryKey: ["command-center"],
    queryFn: async () => {
      try {
        const { data } = await api.get<CommandCenterResponse>("/command-center");
        cacheApiResponse("command-center", data);
        return data;
      } catch (e) {
        const cached = readCachedApiResponse<CommandCenterResponse>("command-center");
        if (cached) return { ...cached, _offline: true } as CommandCenterResponse & { _offline?: boolean };
        throw e;
      }
    },
    refetchInterval: online ? 120_000 : false,
  });

  const refreshM = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<CommandCenterResponse>("/command-center/briefing/refresh");
      return data;
    },
    onSuccess: (data) => {
      qc.setQueryData(["command-center"], data);
      toast("Morning briefing refreshed", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const actionM = useMutation({
    mutationFn: async ({ itemId, action, proposalId, opportunityId }: {
      itemId: string;
      action: string;
      proposalId?: string;
      opportunityId?: string;
    }) => {
      const body = { action, proposalId, opportunityId };
      if (!online) {
        await enqueueAction({
          method: "POST",
          url: `/command-center/attention/${encodeURIComponent(itemId)}/action`,
          body,
        });
        return { status: "queued" };
      }
      const { data } = await api.post(`/command-center/attention/${encodeURIComponent(itemId)}/action`, body);
      return data;
    },
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["command-center"] });
      if (data?.status === "queued") toast("Queued — will sync when online", "success");
      else if (data?.status === "approved") toast("Draft approved — execute from Proposals when ready", "success");
      else if (data?.status === "drafted") toast("Draft created — awaiting approval", "success");
      else toast("Done", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const dismissM = useMutation({
    mutationFn: async (itemId: string) => {
      if (!online) {
        await enqueueAction({ method: "PATCH", url: "/command-center/layout", body: { dismissItemId: itemId } });
        return;
      }
      await api.patch("/command-center/layout", { dismissItemId: itemId });
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["command-center"] }),
  });

  const snoozeM = useMutation({
    mutationFn: async (itemId: string) => {
      const until = new Date(Date.now() + 86400000).toISOString();
      if (!online) {
        await enqueueAction({ method: "PATCH", url: "/command-center/layout", body: { snoozeItemId: itemId, snoozeUntil: until } });
        return;
      }
      await api.patch("/command-center/layout", { snoozeItemId: itemId, snoozeUntil: until });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["command-center"] });
      toast("Snoozed until tomorrow", "success");
    },
  });

  const handleAsk = useCallback(
    (text?: string) => {
      const q = (text ?? askInput).trim();
      if (!q) return;
      router.push(`/strategist?q=${encodeURIComponent(q)}`);
    },
    [askInput, router]
  );

  const data = ccQ.data;
  const hidden = new Set(data?.layout?.hiddenCards ?? []);

  if (ccQ.isError) return <QueryError onRetry={() => ccQ.refetch()} />;
  if (ccQ.isLoading || !data) {
    return (
      <div className="space-y-4 p-4">
        <div className="h-24 animate-pulse rounded-card bg-navy-deep/40" />
        <div className="h-48 animate-pulse rounded-card bg-navy-deep/40" />
      </div>
    );
  }

  const { briefing, attention, suggestions, kpis, clientHealth, scheduledToday } = data;

  return (
    <PullToRefresh onRefresh={() => ccQ.refetch()} className="mx-auto max-w-6xl pb-12">
    <div className="space-y-6 p-4" data-testid="command-center">
      {/* Ask anything bar */}
      <form
        className="flex gap-2 rounded-card-lg border border-accent-royal/20 bg-gradient-to-r from-accent-royal/10 via-navy-base/40 to-accent-cyan/5 p-3 shadow-glow-sm"
        onSubmit={(e) => { e.preventDefault(); handleAsk(); }}
      >
        <input
          value={askInput}
          onChange={(e) => setAskInput(e.target.value)}
          placeholder="Ask Novaro AI anything — or try “what should I focus on today?”"
          className="min-h-[44px] flex-1 rounded-card border border-border-hairline bg-navy-deep/60 px-4 py-2.5 text-base outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan sm:text-sm"
          data-testid="command-center-ask"
        />
        <Btn type="submit" variant="primary">Ask</Btn>
      </form>

      {/* Morning briefing */}
      {!hidden.has("briefing") && (
        <motion.section initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
          <Panel className="overflow-hidden border-accent-royal/15 shadow-panel">
            <div className="flex flex-wrap items-start justify-between gap-3 p-5 pb-0">
              <div>
                <p className="type-eyebrow mb-2">Morning briefing</p>
                <h2 className="type-h1 text-text-primary">{briefing.greeting}</h2>
                <p className="type-body mt-2 max-w-3xl text-text-secondary">{briefing.summary}</p>
              </div>
              <Btn variant="ghost" className="shrink-0 text-xs" disabled={refreshM.isPending} onClick={() => refreshM.mutate()}>
                Refresh
              </Btn>
            </div>
            <div className="mt-5 grid gap-5 p-5 pt-0 md:grid-cols-2">
              {briefing.wins.length > 0 && (
                <div className="rounded-card border border-border-hairline bg-navy-deep/40 p-4">
                  <p className="type-label mb-2 text-status-green">Wins</p>
                  <ul className="type-caption space-y-1.5 text-text-secondary">
                    {briefing.wins.map((w, i) => <li key={i}>{w}</li>)}
                  </ul>
                </div>
              )}
              {briefing.risks.length > 0 && (
                <div className="rounded-card border border-border-hairline bg-navy-deep/40 p-4">
                  <p className="type-label mb-2 text-status-amber">Needs attention</p>
                  <ul className="type-caption space-y-1.5 text-text-secondary">
                    {briefing.risks.map((r, i) => <li key={i}>{r}</li>)}
                  </ul>
                </div>
              )}
            </div>
            {briefing.topActions?.length > 0 && (
              <div className="flex flex-wrap gap-2 border-t border-divider p-5">
                {briefing.topActions.map((a) => (
                  <Link key={a.rank} href={a.href || "/strategist"} className="rounded-full border border-border-hairline bg-navy-deep/30 px-3 py-1.5 type-caption transition-colors hover:border-accent-cyan/40 hover:bg-accent-royal/8">
                    <span className="type-data text-accent-cyan">{a.rank}.</span> {a.title}
                  </Link>
                ))}
              </div>
            )}
          </Panel>
        </motion.section>
      )}

      {/* Needs your attention */}
      {!hidden.has("attention") && (
        <section>
          <h2 className="section-heading mb-4 flex items-center gap-2">
            Needs your attention
            <Badge>{attention.length}</Badge>
          </h2>
          {attention.length === 0 ? (
            <ModuleEmptyState preset="command-center-clear" />
          ) : (
            <div className="space-y-2">
              {attention.map((item) => (
                <div key={item.id} className="md:hidden">
                  <AttentionItemMobile
                    item={item}
                    pending={actionM.isPending}
                    onApprove={item.actionType === "approve" && item.proposalId ? () => actionM.mutate({ itemId: item.id, action: "approve", proposalId: item.proposalId! }) : undefined}
                    onDraft={item.actionType === "draft_action" && item.opportunityId ? () => actionM.mutate({ itemId: item.id, action: "draft_action", opportunityId: item.opportunityId! }) : undefined}
                    onSnooze={() => snoozeM.mutate(item.id)}
                    onDismiss={() => dismissM.mutate(item.id)}
                  />
                </div>
              ))}
              {attention.map((item) => (
                <Panel key={`desktop-${item.id}`} className="hidden flex-col gap-2 p-3 sm:flex-row sm:items-center sm:justify-between md:flex">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2 mb-0.5">
                      <span>{KIND_ICONS[item.kind] ?? "•"}</span>
                      <span className="text-[10px] uppercase text-text-muted">{item.clientName}</span>
                      <Badge className="text-[9px]">{item.kind.replace("_", " ")}</Badge>
                    </div>
                    <p className="text-sm font-medium truncate">{item.title}</p>
                    <p className="text-xs text-text-muted truncate">{item.reason}</p>
                  </div>
                  <div className="flex shrink-0 gap-1">
                    {item.actionType === "approve" && item.proposalId ? (
                      <Btn
                        variant="primary"
                        className="text-xs"
                        disabled={actionM.isPending}
                        onClick={() => actionM.mutate({ itemId: item.id, action: "approve", proposalId: item.proposalId! })}
                      >
                        {item.actionLabel}
                      </Btn>
                    ) : item.actionType === "draft_action" && item.opportunityId ? (
                      <Btn
                        variant="primary"
                        className="text-xs"
                        disabled={actionM.isPending}
                        onClick={() => actionM.mutate({ itemId: item.id, action: "draft_action", opportunityId: item.opportunityId! })}
                      >
                        {item.actionLabel}
                      </Btn>
                    ) : (
                      <Link href={item.actionHref || "/"}>
                        <Btn variant="ghost" className="text-xs">{item.actionLabel}</Btn>
                      </Link>
                    )}
                    <Btn variant="ghost" className="text-xs text-text-muted" onClick={() => dismissM.mutate(item.id)}>Dismiss</Btn>
                  </div>
                </Panel>
              ))}
            </div>
          )}
        </section>
      )}

      {/* Proactive suggestions */}
      {!hidden.has("suggestions") && suggestions.length > 0 && (
        <section>
          <h2 className="text-sm font-semibold mb-3">Proactive suggestions</h2>
          <div className="grid gap-2 md:grid-cols-2">
            {suggestions.map((s) => (
              <Panel key={s.id} className="p-3">
                <p className="text-[10px] text-text-muted">{s.clientName} · {s.kind}</p>
                <p className="text-sm font-medium mt-0.5">{s.title}</p>
                <p className="text-xs text-text-secondary mt-1 line-clamp-2">{s.reasoning}</p>
                {s.opportunityId && (
                  <Btn
                    variant="ghost"
                    className="text-xs mt-2"
                    disabled={actionM.isPending}
                    onClick={() => actionM.mutate({ itemId: s.id, action: "draft_action", opportunityId: s.opportunityId! })}
                  >
                    {s.actionLabel}
                  </Btn>
                )}
              </Panel>
            ))}
          </div>
        </section>
      )}

      {/* At-a-glance status */}
      {!hidden.has("status") && (
        <section className="space-y-5">
          <h2 className="section-heading">At a glance</h2>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {kpis.map((k) => (
              <Panel key={k.label} className="p-4 text-center">
                <p className="type-label">{k.label}</p>
                <p className="type-data mt-2 text-xl font-semibold text-text-primary">{k.value}</p>
                {k.delta != null && (
                  <p className={cn("type-caption mt-1", k.trend === "up" ? "text-status-green" : k.trend === "down" ? "text-status-red" : "text-text-muted")}>
                    {k.delta >= 0 ? "+" : ""}{k.delta.toFixed(0)}%
                  </p>
                )}
              </Panel>
            ))}
          </div>
          {clientHealth.length > 0 && (
            <div>
              <p className="text-xs text-text-muted mb-2">Client health</p>
              <div className="flex flex-wrap gap-2">
                {clientHealth.map((c) => (
                  <Link
                    key={c.clientId}
                    href={`/analytics?clientId=${c.clientId}`}
                    className="flex items-center gap-1.5 rounded-full border border-border-hairline px-2.5 py-1 text-xs hover:border-accent-cyan/40"
                  >
                    <RagDot rag={c.rag} />
                    {c.clientName}
                    <span className="text-text-muted">{c.healthScore}</span>
                  </Link>
                ))}
              </div>
            </div>
          )}
          {scheduledToday.length > 0 && (
            <div>
              <p className="text-xs text-text-muted mb-2">Scheduled today</p>
              <ul className="text-xs space-y-1">
                {scheduledToday.map((s, i) => (
                  <li key={i} className="text-text-secondary">
                    <span className="text-text-muted">{s.clientName}</span> · {s.title} ({s.channel})
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      <p className="text-[10px] text-text-muted text-center">
        {data.clientCount} clients · {user?.role} view · Briefing date {briefing.briefingDate || "today"}
      </p>
    </div>
    </PullToRefresh>
  );
}
