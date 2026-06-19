"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";
import { formatINR } from "@/lib/format";
import type { BillingUsage, Subscription } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { PanelSkeleton } from "@/components/ui/skeleton";

export function BillingPage() {
  const { data: sub, isLoading: subLoading } = useQuery({
    queryKey: ["billing-subscription"],
    queryFn: async () => {
      const { data } = await api.get<Subscription>("/billing/subscription");
      return data;
    },
  });

  const { data: usage, isLoading: usageLoading } = useQuery({
    queryKey: ["billing-usage"],
    queryFn: async () => {
      const { data } = await api.get<BillingUsage>("/billing/usage");
      return data;
    },
  });

  if (subLoading || usageLoading) return <PanelSkeleton rows={6} />;

  const limits = usage?.limits;
  const team = usage?.teamUsage;

  return (
    <div className="space-y-6">
      <Panel title="Your plan" subtitle="Agency subscription — separate from client invoice payments">
        {sub && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <p className="text-xs text-text-muted uppercase">Plan</p>
              <p className="text-lg font-heading font-bold capitalize">{sub.plan}</p>
            </div>
            <div>
              <p className="text-xs text-text-muted uppercase">Status</p>
              <p className="text-lg capitalize">{sub.status}</p>
            </div>
            <div>
              <p className="text-xs text-text-muted uppercase">Price</p>
              <p className="text-lg">{formatINR(sub.amountInr)}/mo</p>
            </div>
            <div>
              <p className="text-xs text-text-muted uppercase">Renews</p>
              <p className="text-lg">{new Date(sub.currentPeriodEnd).toLocaleDateString()}</p>
            </div>
          </div>
        )}
        <p className="mt-4 text-sm text-text-muted">
          Need more clients or AI calls?{" "}
          <Link href="/settings" className="text-accent-cyan">
            Contact support to upgrade
          </Link>
        </p>
      </Panel>

      <Panel title="Team usage" subtitle="Current period vs plan limits">
        {team && limits && (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <UsageBar label="Clients" used={team.clients} max={limits.maxClients} />
            <UsageBar label="Workflows" used={team.workflows} max={limits.maxWorkflows} />
            <UsageBar label="Funnels" used={team.funnels} max={limits.maxFunnels} />
            <UsageBar label="AI calls" used={team.aiCallsMonth} max={limits.maxAiCallsMonthly} />
          </div>
        )}
      </Panel>

      <Panel title="Per-client usage">
        {!usage?.clients?.length ? (
          <p className="text-sm text-text-muted">No clients yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-text-muted border-b border-border-hairline text-xs">
                  <th className="py-2 pr-4">Client</th>
                  <th className="py-2 pr-4">Workflows</th>
                  <th className="py-2 pr-4">Funnels</th>
                  <th className="py-2 pr-4">AI calls</th>
                  <th className="py-2">Integrations</th>
                </tr>
              </thead>
              <tbody>
                {usage.clients.map((c) => (
                  <tr key={c.clientId} className="border-b border-border-hairline/50">
                    <td className="py-2 pr-4 font-medium">{c.clientName}</td>
                    <td className="py-2 pr-4">{c.workflows}</td>
                    <td className="py-2 pr-4">{c.funnels}</td>
                    <td className="py-2 pr-4">{c.aiCallsMonth}</td>
                    <td className="py-2">{c.integrationsConnected}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}

function UsageBar({
  label,
  used,
  max,
}: {
  label: string;
  used: number;
  max: number;
}) {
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
          className={`h-full rounded-full ${warn ? "bg-status-amber" : "bg-accent-cyan"}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
