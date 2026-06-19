"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { usePermissions } from "@/hooks/use-permissions";
import type { Client, FounderDashboard, OverviewResponse, Paginated } from "@/lib/types";
import { formatINR, formatNumber } from "@/lib/format";
import { RunPageShell } from "@/components/run/run-page-shell";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { DownloadReportBtn } from "@/components/ui/download-report-btn";
import { Btn } from "@/components/ui/btn";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { useConfirm } from "@/components/ui/modal";
import { ClientSetupRerunButton } from "@/components/clients/client-setup-rerun-button";
import { cn } from "@/lib/cn";

function computeSetupPct(client: Client): number {
  const p = client.brandProfile;
  if (!p) return client.status === "onboarding" ? 0 : 15;
  const checks = [
    !!(p.brandName || p.oneLiner),
    !!p.description,
    (p.offerings?.length ?? 0) > 0,
    (p.personas?.length ?? 0) > 0,
    !!p.voice?.tone,
    (p.goals?.goals?.length ?? 0) > 0,
  ];
  return Math.round((checks.filter(Boolean).length / checks.length) * 100);
}

function ClientCard({
  client,
  overview,
  healthScore,
  setupPct,
  active,
  onSelect,
  onExport,
  onErase,
  showDpdp,
  showRerun,
}: {
  client: Client;
  overview?: OverviewResponse;
  healthScore?: number;
  setupPct: number;
  active: boolean;
  onSelect: () => void;
  onExport?: () => void;
  onErase?: () => void;
  showDpdp?: boolean;
  showRerun?: boolean;
}) {
  return (
    <motion.div className={cn("glass-card w-full p-5", active && "ring-2 ring-accent-royal/60")}>
      <button
        type="button"
        onClick={onSelect}
        className="w-full text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan rounded-card"
      >
        <div className="flex items-start justify-between gap-2">
          <div>
            <h3 className="font-heading text-lg font-semibold text-text-primary">{client.name}</h3>
            <p className="mt-0.5 text-sm text-text-muted">
              {client.industry} · {client.type}
            </p>
          </div>
          <span
            className={cn(
              "rounded-full px-2 py-0.5 text-[10px] uppercase tracking-wide",
              client.status === "active"
                ? "bg-status-green/15 text-status-green"
                : client.status === "onboarding"
                  ? "bg-status-amber/15 text-status-amber"
                  : "bg-text-muted/15 text-text-muted"
            )}
          >
            {client.status}
          </span>
        </div>

        <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
          <div className="rounded-card bg-navy-deep/40 px-2 py-1.5">
            <p className="text-[10px] uppercase text-text-muted">Health</p>
            <p className="text-sm font-medium text-accent-cyan">{healthScore ?? "—"}</p>
          </div>
          <div className="rounded-card bg-navy-deep/40 px-2 py-1.5">
            <p className="text-[10px] uppercase text-text-muted">Setup</p>
            <p className="text-sm font-medium">{setupPct}%</p>
          </div>
          <div className="rounded-card bg-navy-deep/40 px-2 py-1.5 col-span-2 sm:col-span-1">
            <p className="text-[10px] uppercase text-text-muted">ROAS</p>
            <p className="text-sm font-medium">{overview ? `${overview.kpis.roas.toFixed(1)}x` : "—"}</p>
          </div>
        </div>

        {overview ? (
          <div className="mt-3 grid grid-cols-3 gap-2 border-t border-border-hairline pt-3 text-xs">
            <div>
              <p className="text-text-muted">Leads</p>
              <p className="font-medium">{formatNumber(overview.kpis.leads)}</p>
            </div>
            <div>
              <p className="text-text-muted">Revenue</p>
              <p className="font-medium">{formatINR(overview.kpis.revenue, true)}</p>
            </div>
            <div>
              <p className="text-text-muted">Spend</p>
              <p className="font-medium">{formatINR(overview.kpis.spend, true)}</p>
            </div>
          </div>
        ) : (
          <div className="mt-3 h-8 animate-pulse rounded-card bg-navy-base/60" />
        )}

        <p className="mt-3 text-xs text-accent-cyan">
          {active ? "Currently selected · filters entire app" : "Click to switch client"}
        </p>
      </button>
      <div className="mt-3 border-t border-border-hairline pt-3 flex flex-wrap gap-2">
        <DownloadReportBtn clientId={client._id} clientName={client.name} className="text-xs" />
        {showDpdp && onExport && (
          <Btn variant="ghost" className="text-xs" onClick={onExport}>
            Export data
          </Btn>
        )}
        {showDpdp && onErase && (
          <Btn variant="ghost" className="text-xs text-status-red" onClick={onErase}>
            Erase client
          </Btn>
        )}
        {showRerun && client.status === "active" && <ClientSetupRerunButton clientId={client._id} />}
        {client.status === "onboarding" && showRerun && (
          <Btn variant="ghost" className="text-xs" onClick={onSelect}>
            Resume setup
          </Btn>
        )}
      </div>
    </motion.div>
  );
}

export function ClientsPage() {
  const router = useRouter();
  const { clients, clientId, setClientId, loading } = useClient();
  const { canManage, canAdmin } = usePermissions();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [search, setSearch] = useState("");

  const handleExport = async (id: string, name: string) => {
    try {
      const res = await api.get(`/clients/${id}/export`, { responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${name.replace(/\s+/g, "-").toLowerCase()}-export.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast("Client data exported", "success");
    } catch (e) {
      toast(getErrorMessage(e), "error");
    }
  };

  const handleErase = async (id: string, name: string) => {
    const ok = await confirm({
      title: "Erase client data?",
      message: `Permanently erase all data for "${name}"? This cannot be undone (DPDP erasure).`,
      confirmLabel: "Erase",
    });
    if (!ok) return;
    try {
      await api.post(`/clients/${id}/erase`, null, {
        params: { reason: "Founder-initiated DPDP erasure" },
      });
      toast("Client erased", "success");
      queryClient.invalidateQueries({ queryKey: ["clients"] });
    } catch (e) {
      toast(getErrorMessage(e), "error");
    }
  };

  const clientsQ = useQuery({
    queryKey: ["clients", "page"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Client>>("/clients", { params: { pageSize: 50 } });
      return data.items;
    },
    initialData: clients.length ? clients : undefined,
  });

  const healthQ = useQuery({
    queryKey: ["founder-dashboard"],
    queryFn: async () => {
      const { data } = await api.get<FounderDashboard>("/clients/founder-dashboard");
      return data;
    },
  });

  const healthByClient = useMemo(() => {
    const map = new Map<string, number>();
    for (const c of healthQ.data?.clients ?? []) {
      map.set(c.clientId, c.healthScore);
    }
    return map;
  }, [healthQ.data?.clients]);

  const overviewQueries = useQueries({
    queries: (clientsQ.data ?? []).map((c) => ({
      queryKey: ["overview", c._id, "30d"],
      queryFn: async () => {
        const { data } = await api.get<OverviewResponse>("/analytics/overview", {
          params: { clientId: c._id, range: "30d" },
        });
        return data;
      },
      enabled: !!c._id,
    })),
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = clientsQ.data ?? [];
    if (!q) return list;
    return list.filter(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        c.industry.toLowerCase().includes(q) ||
        c.status.includes(q)
    );
  }, [clientsQ.data, search]);

  const handleSelect = (id: string) => {
    setClientId(id);
    const client = clientsQ.data?.find((c) => c._id === id);
    if (client?.status === "onboarding") {
      router.push(`/clients/setup/${id}`);
      return;
    }
    router.push("/");
  };

  if (loading || clientsQ.isLoading) {
    return (
      <RunPageShell testId="clients-page" title="Clients" subtitle="Client list, health, and setup wizard" requireClient={false}>
        <div className="grid gap-4 sm:grid-cols-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <PanelSkeleton key={i} rows={4} />
          ))}
        </div>
      </RunPageShell>
    );
  }

  return (
    <RunPageShell
      testId="clients-page"
      title="Clients"
      subtitle="Client list with health scores, setup completeness, and guided onboarding"
      requireClient={false}
      action={
        canManage ? (
          <Btn onClick={() => router.push("/clients/setup")} data-testid="onboard-new-client">
            Client setup wizard
          </Btn>
        ) : undefined
      }
      toolbar={
        <ListToolbar search={search} onSearchChange={setSearch} searchPlaceholder="Search clients…" />
      }
    >
      {clientsQ.isError ? (
        <QueryError onRetry={() => clientsQ.refetch()} />
      ) : !filtered.length ? (
        <EmptyState
          title={search ? "No matches" : "No clients yet"}
          description={
            search ? "Try a different search term." : "Onboard your first client with the guided setup wizard."
          }
          action={
            !search && canManage ? (
              <Btn onClick={() => router.push("/clients/setup")} data-testid="onboard-new-client">
                Start client setup
              </Btn>
            ) : undefined
          }
        />
      ) : (
        <>
          {canManage && (
            <div className="flex justify-end">
              <Btn variant="ghost" onClick={() => router.push("/clients/profile")}>
                Knowledge base
              </Btn>
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-2">
            {filtered.map((client) => {
              const idx = (clientsQ.data ?? []).findIndex((c) => c._id === client._id);
              return (
                <ClientCard
                  key={client._id}
                  client={client}
                  overview={idx >= 0 ? overviewQueries[idx]?.data : undefined}
                  healthScore={healthByClient.get(client._id)}
                  setupPct={computeSetupPct(client)}
                  active={client._id === clientId}
                  onSelect={() => handleSelect(client._id)}
                  showDpdp={canManage || canAdmin}
                  showRerun={canManage}
                  onExport={() => handleExport(client._id, client.name)}
                  onErase={canAdmin ? () => handleErase(client._id, client.name) : undefined}
                />
              );
            })}
          </div>
        </>
      )}
    </RunPageShell>
  );
}
