"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useSubAccount } from "@/contexts/sub-account-context";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { AgencyOverview } from "@/lib/types";
import { formatINR, formatNumber } from "@/lib/format";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

function healthColor(score: number) {
  if (score >= 75) return "text-status-green";
  if (score >= 50) return "text-accent-cyan";
  return "text-status-red";
}

export function AgencyDashboardPage() {
  const { subAccountId, subAccount, subAccounts, setSubAccountId } = useSubAccount();
  const { clients } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [showClone, setShowClone] = useState(false);
  const [templateId, setTemplateId] = useState("");
  const [cloneName, setCloneName] = useState("");
  const [cloneEmail, setCloneEmail] = useState("");

  const { data: overview, isLoading } = useQuery({
    queryKey: ["agency-overview", subAccountId],
    queryFn: async () => {
      const { data } = await api.get<AgencyOverview>(
        `/sub-accounts/${subAccountId}/overview`,
        { params: { range: "30d" } }
      );
      return data;
    },
    enabled: !!subAccountId,
  });

  const cloneClient = useMutation({
    mutationFn: async () => {
      const { data } = await api.post(
        `/clients/${templateId}/clone-setup`,
        {
          name: cloneName,
          industry: "General",
          type: "service",
          contactEmail: cloneEmail,
          includeWorkflows: true,
          includeFunnels: true,
          includeContent: true,
        },
        { params: { subAccountId } }
      );
      return data;
    },
    onSuccess: (data) => {
      toast(`Cloned setup — ${Object.values(data.cloned as Record<string, number>).reduce((a, b) => a + b, 0)} items`, "success");
      setShowClone(false);
      queryClient.invalidateQueries({ queryKey: ["clients"] });
      queryClient.invalidateQueries({ queryKey: ["agency-overview", subAccountId] });
      queryClient.invalidateQueries({ queryKey: ["sub-accounts"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (!subAccountId) {
    return <PanelSkeleton />;
  }

  const accent = subAccount?.branding?.accentColor || "#2a6bff";
  const limits = subAccount?.usageLimits;
  const usage = subAccount?.usage;

  return (
    <div className="space-y-6" data-testid="agency-page">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="type-h1 text-text-primary">Agency overview</h1>
          <p className="mt-1.5 type-body text-text-muted">
            Roll-up across all clients in this sub-account
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {subAccounts.length > 1 && (
            <select
              value={subAccountId}
              onChange={(e) => setSubAccountId(e.target.value)}
              className="rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 type-body text-text-primary"
            >
              {subAccounts.map((s) => (
                <option key={s._id} value={s._id}>
                  {s.name}
                </option>
              ))}
            </select>
          )}
          <Btn onClick={() => setShowClone(true)}>Clone setup to new client</Btn>
        </div>
      </div>

      {subAccount && (
        <div
          className="rounded-card border border-border-hairline p-4 flex flex-wrap gap-6"
          style={{ borderColor: `${accent}44` }}
        >
          <div>
            <p className="text-xs text-text-muted">White-label</p>
            <p className="font-medium">{subAccount.branding.brandName || subAccount.name}</p>
          </div>
          {limits && usage && (
            <div>
              <p className="text-xs text-text-muted">Usage</p>
              <p className="text-sm">
                {usage.clients}/{limits.maxClients} clients · {usage.workflows}/{limits.maxWorkflows} workflows
              </p>
            </div>
          )}
        </div>
      )}

      {isLoading ? (
        <PanelSkeleton />
      ) : overview ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Panel title="Total spend">
              <p className="text-2xl font-heading">{formatINR(overview.totalSpend, true)}</p>
            </Panel>
            <Panel title="Total leads">
              <p className="text-2xl font-heading">{formatNumber(overview.totalLeads)}</p>
            </Panel>
            <Panel title="MRR">
              <p className="text-2xl font-heading">{formatINR(overview.totalMrr, true)}</p>
            </Panel>
            <Panel title="Avg health">
              <p className={cn("text-2xl font-heading", healthColor(overview.avgHealthScore))}>
                {overview.avgHealthScore}
              </p>
            </Panel>
          </div>

          <Panel title="Clients">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-text-muted border-b border-border-hairline">
                    <th className="pb-2 pr-4">Client</th>
                    <th className="pb-2 pr-4">Health</th>
                    <th className="pb-2 pr-4">Deals</th>
                    <th className="pb-2 pr-4">Overdue</th>
                    <th className="pb-2 pr-4">Approvals</th>
                    <th className="pb-2 pr-4">Last activity</th>
                    <th className="pb-2 pr-4">Spend</th>
                    <th className="pb-2 pr-4">Leads</th>
                    <th className="pb-2 pr-4">MRR</th>
                    <th className="pb-2">ROAS</th>
                  </tr>
                </thead>
                <tbody>
                  {overview.clients.map((row) => (
                    <tr key={row.clientId} className="border-b border-border-hairline/50">
                      <td className="py-2 pr-4 font-medium">{row.name}</td>
                      <td className={cn("py-2 pr-4", healthColor(row.healthScore))}>
                        {row.healthScore}
                      </td>
                      <td className="py-2 pr-4">{row.activeDeals ?? 0}</td>
                      <td
                        className={cn(
                          "py-2 pr-4",
                          (row.overdueInvoices ?? 0) > 0 && "text-status-red"
                        )}
                      >
                        {row.overdueInvoices ?? 0}
                      </td>
                      <td className="py-2 pr-4">{row.pendingApprovals ?? 0}</td>
                      <td className="py-2 pr-4 text-text-muted">
                        {row.lastActivityAt
                          ? new Date(row.lastActivityAt).toLocaleDateString(undefined, {
                              month: "short",
                              day: "numeric",
                            })
                          : "—"}
                      </td>
                      <td className="py-2 pr-4">{formatINR(row.spend, true)}</td>
                      <td className="py-2 pr-4">{formatNumber(row.leads)}</td>
                      <td className="py-2 pr-4">{formatINR(row.mrr, true)}</td>
                      <td className="py-2">{row.roas.toFixed(1)}x</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </>
      ) : null}

      {showClone && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="rounded-card-lg border border-border-hairline bg-navy-base p-6 max-w-md w-full space-y-4">
            <h3 className="font-heading font-medium">Clone full setup</h3>
            <p className="text-xs text-text-muted">
              Copies workflows, funnels, forms, landing pages, and content plan from a template client.
            </p>
            <label className="block text-sm">
              <span className="text-xs text-text-muted">Template client</span>
              <select
                value={templateId}
                onChange={(e) => setTemplateId(e.target.value)}
                className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
              >
                <option value="">Select…</option>
                {clients.map((c) => (
                  <option key={c._id} value={c._id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </label>
            <input
              placeholder="New client name"
              value={cloneName}
              onChange={(e) => setCloneName(e.target.value)}
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
            />
            <input
              placeholder="Contact email"
              type="email"
              value={cloneEmail}
              onChange={(e) => setCloneEmail(e.target.value)}
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
            />
            <div className="flex gap-2">
              <Btn
                disabled={!templateId || !cloneName || !cloneEmail || cloneClient.isPending}
                onClick={() => cloneClient.mutate()}
              >
                {cloneClient.isPending ? "Cloning…" : "Create client"}
              </Btn>
              <Btn variant="ghost" onClick={() => setShowClone(false)}>
                Cancel
              </Btn>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
