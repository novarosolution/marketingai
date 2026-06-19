"use client";

import { useRouter } from "next/navigation";
import { useQueries, useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import type { Client, OverviewResponse, Paginated } from "@/lib/types";
import { formatINR, formatNumber } from "@/lib/format";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { DownloadReportBtn } from "@/components/ui/download-report-btn";
import { cn } from "@/lib/cn";

function ClientCard({
  client,
  overview,
  active,
  onSelect,
}: {
  client: Client;
  overview?: OverviewResponse;
  active: boolean;
  onSelect: () => void;
}) {
  return (
    <motion.div
      className={cn(
        "glass-card w-full p-5",
        active && "ring-2 ring-accent-royal/60"
      )}
    >
      <button
        type="button"
        onClick={onSelect}
        className="w-full text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan rounded-card"
      >
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="font-heading text-lg font-semibold text-text-primary">
            {client.name}
          </h3>
          <p className="mt-0.5 text-sm text-text-muted">
            {client.industry} · {client.type}
          </p>
        </div>
        <span
          className={cn(
            "rounded-full px-2 py-0.5 text-[10px] uppercase tracking-wide",
            client.status === "active"
              ? "bg-status-green/15 text-status-green"
              : "bg-text-muted/15 text-text-muted"
          )}
        >
          {client.status}
        </span>
      </div>

      {client.brandNotes && (
        <p className="mt-3 line-clamp-2 text-sm text-text-secondary">
          {client.brandNotes}
        </p>
      )}

      {overview ? (
        <div className="mt-4 grid grid-cols-2 gap-3 border-t border-border-hairline pt-4 sm:grid-cols-4">
          <div>
            <p className="text-[10px] uppercase text-text-muted">ROAS</p>
            <p className="text-sm font-medium text-text-primary">
              {overview.kpis.roas.toFixed(2)}x
            </p>
          </div>
          <div>
            <p className="text-[10px] uppercase text-text-muted">Leads</p>
            <p className="text-sm font-medium text-text-primary">
              {formatNumber(overview.kpis.leads)}
            </p>
          </div>
          <div>
            <p className="text-[10px] uppercase text-text-muted">Revenue</p>
            <p className="text-sm font-medium text-text-primary">
              {formatINR(overview.kpis.revenue, true)}
            </p>
          </div>
          <div>
            <p className="text-[10px] uppercase text-text-muted">Spend</p>
            <p className="text-sm font-medium text-text-primary">
              {formatINR(overview.kpis.spend, true)}
            </p>
          </div>
        </div>
      ) : (
        <div className="mt-4 h-12 animate-pulse rounded-card bg-navy-base/60" />
      )}

      <p className="mt-3 text-xs text-accent-cyan">
        {active ? "Currently selected · filters entire app" : "Click to switch client"}
      </p>
      </button>
      <div className="mt-3 border-t border-border-hairline pt-3">
        <DownloadReportBtn clientId={client._id} clientName={client.name} className="text-xs" />
      </div>
    </motion.div>
  );
}

export function ClientsPage() {
  const router = useRouter();
  const { clients, clientId, setClientId, loading } = useClient();

  const { data: allClients, isLoading } = useQuery({
    queryKey: ["clients", "page"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Client>>("/clients", {
        params: { pageSize: 50 },
      });
      return data.items;
    },
    initialData: clients.length ? clients : undefined,
  });

  const overviewQueries = useQueries({
    queries: (allClients ?? []).map((c) => ({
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

  const handleSelect = (id: string) => {
    setClientId(id);
    router.push("/");
  };

  if (loading || isLoading) {
    return (
      <div className="grid gap-4 sm:grid-cols-2">
        {Array.from({ length: 4 }).map((_, i) => (
          <PanelSkeleton key={i} rows={4} />
        ))}
      </div>
    );
  }

  if (!allClients?.length) {
    return (
      <EmptyState
        title="No clients yet"
        description="Add clients via the API or run the seed script."
      />
    );
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-2">
      {allClients.map((client, i) => (
        <ClientCard
          key={client._id}
          client={client}
          overview={overviewQueries[i]?.data}
          active={client._id === clientId}
          onSelect={() => handleSelect(client._id)}
        />
      ))}
    </div>
  );
}
