"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";
import { formatINR } from "@/lib/format";
import type { BillingUsage, Subscription } from "@/lib/types";
import { RunPageShell } from "@/components/run/run-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { QueryError } from "@/components/ui/query-error";
import { EmptyState } from "@/components/ui/empty-state";
import { Table } from "@/components/ui/table";
import { cn } from "@/lib/cn";

export function BillingPage() {
  const subQ = useQuery({
    queryKey: ["billing-subscription"],
    queryFn: async () => {
      const { data } = await api.get<Subscription>("/billing/subscription");
      return data;
    },
  });

  const usageQ = useQuery({
    queryKey: ["billing-usage"],
    queryFn: async () => {
      const { data } = await api.get<BillingUsage>("/billing/usage");
      return data;
    },
  });

  const sub = subQ.data;
  const usage = usageQ.data;
  const limits = usage?.limits;
  const team = usage?.teamUsage;
  const loading = subQ.isLoading || usageQ.isLoading;
  const hasError = subQ.isError || usageQ.isError;

  return (
    <RunPageShell
      testId="billing-page"
      title="Billing"
      subtitle="Agency SaaS plan, usage limits, and upgrade path"
      requireClient={false}
      action={
        <Link href="/settings?tab=team">
          <Btn variant="ghost">Contact support to upgrade</Btn>
        </Link>
      }
    >
      {loading ? null : hasError ? (
        <QueryError
          onRetry={() => {
            subQ.refetch();
            usageQ.refetch();
          }}
        />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Panel title="Plan">
              <p className="font-heading text-2xl font-bold capitalize">{sub?.plan ?? "—"}</p>
              <p className="type-caption text-text-muted capitalize">{sub?.status}</p>
            </Panel>
            <Panel title="Monthly price">
              <p className="font-heading text-2xl font-bold">{sub ? formatINR(sub.amountInr) : "—"}</p>
              <p className="type-caption text-text-muted">per month</p>
            </Panel>
            <Panel title="Renews">
              <p className="font-heading text-2xl font-bold">
                {sub ? new Date(sub.currentPeriodEnd).toLocaleDateString() : "—"}
              </p>
            </Panel>
            <Panel title="Clients used">
              <p className="font-heading text-2xl font-bold">
                {team && limits ? `${team.clients} / ${limits.maxClients}` : "—"}
              </p>
              <p className="type-caption text-text-muted">of plan limit</p>
            </Panel>
          </div>

          <Panel title="Team usage" subtitle="Current period vs plan limits">
            {team && limits ? (
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <UsageBar label="Clients" used={team.clients} max={limits.maxClients} />
                <UsageBar label="Workflows" used={team.workflows} max={limits.maxWorkflows} />
                <UsageBar label="Funnels" used={team.funnels} max={limits.maxFunnels} />
                <UsageBar label="AI calls" used={team.aiCallsMonth} max={limits.maxAiCallsMonthly} />
              </div>
            ) : (
              <EmptyState title="No usage data" description="Usage appears after you create clients." className="py-4" />
            )}
          </Panel>

          <Panel title="Per-client usage">
            {!usage?.clients?.length ? (
              <EmptyState title="No clients" description="Client usage breakdown appears here." className="py-4" />
            ) : (
              <Table
                data={usage.clients}
                keyFn={(c) => c.clientId}
                stickyHeader
                columns={[
                  { key: "name", header: "Client", render: (c) => c.clientName },
                  {
                    key: "workflows",
                    header: "Workflows",
                    render: (c) => (
                      <span className={cn(c.overLimit?.workflows && "text-status-amber")}>
                        {c.workflows}
                        {c.limits ? ` / ${c.limits.maxWorkflows}` : ""}
                      </span>
                    ),
                  },
                  {
                    key: "funnels",
                    header: "Funnels",
                    render: (c) => (
                      <span className={cn(c.overLimit?.funnels && "text-status-amber")}>
                        {c.funnels}
                        {c.limits ? ` / ${c.limits.maxFunnels}` : ""}
                      </span>
                    ),
                  },
                  {
                    key: "ai",
                    header: "AI calls",
                    render: (c) => (
                      <span className={cn(c.overLimit?.ai && "text-status-amber")}>
                        {c.aiCallsMonth}
                        {c.limits ? ` / ${c.limits.maxAiCallsMonthly}` : ""}
                      </span>
                    ),
                  },
                  { key: "integrations", header: "Integrations", render: (c) => c.integrationsConnected },
                ]}
              />
            )}
          </Panel>

          <p className="type-caption text-text-muted">
            Agency subscription is separate from client invoice payments. Need more capacity?{" "}
            <Link href="/settings" className="text-accent-cyan">
              Open settings
            </Link>{" "}
            to contact support.
          </p>
        </>
      )}
    </RunPageShell>
  );
}

function UsageBar({ label, used, max }: { label: string; used: number; max: number }) {
  const pct = max ? Math.min(100, Math.round((used / max) * 100)) : 0;
  const warn = pct >= 85;
  return (
    <div className="rounded-card border border-border-hairline bg-navy-deep/40 p-3">
      <div className="flex justify-between text-xs mb-1">
        <span className="text-text-muted">{label}</span>
        <span className={warn ? "text-status-amber" : ""}>
          {used} / {max}
        </span>
      </div>
      <div className="h-1.5 rounded-full bg-navy-base overflow-hidden">
        <div
          className={cn("h-full rounded-full", warn ? "bg-status-amber" : "bg-accent-cyan")}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
