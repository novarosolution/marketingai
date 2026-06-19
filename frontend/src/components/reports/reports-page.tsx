"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  AttributionResult,
  MonthlySummaryResponse,
  Paginated,
  ReportShare,
  ScheduledReport,
} from "@/lib/types";
import { formatINR } from "@/lib/format";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

const TABS = ["Scheduler", "Attribution", "AI Summary"] as const;

export function ReportsPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<(typeof TABS)[number]>("Scheduler");
  const [recipients, setRecipients] = useState("");
  const [brandName, setBrandName] = useState("Novaro AI");
  const [attrModel, setAttrModel] = useState<"first" | "last" | "linear">("linear");
  const [summary, setSummary] = useState<MonthlySummaryResponse | null>(null);
  const [shareUrl, setShareUrl] = useState("");

  const { data: schedules, isLoading } = useQuery({
    queryKey: ["scheduled-reports", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<ScheduledReport>>("/reports/schedules", {
        params: { clientId, pageSize: 20 },
      });
      return data.items;
    },
    enabled: !!clientId && tab === "Scheduler",
  });

  const { data: attribution, isLoading: attrLoading } = useQuery({
    queryKey: ["attribution", clientId, attrModel],
    queryFn: async () => {
      const { data } = await api.get<AttributionResult>("/analytics/attribution", {
        params: { clientId, model: attrModel, range: "30d" },
      });
      return data;
    },
    enabled: !!clientId && tab === "Attribution",
  });

  const createSchedule = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<ScheduledReport>("/reports/schedules", {
        clientId,
        name: "Monthly Performance Report",
        frequency: "monthly",
        dayOfMonth: 1,
        recipients: recipients.split(",").map((e) => e.trim()).filter(Boolean),
        range: "30d",
        enabled: true,
        whiteLabel: { brandName, logoUrl: "", accentColor: "#2a6bff" },
      });
      return data;
    },
    onSuccess: () => {
      toast("Report schedule created", "success");
      setRecipients("");
      queryClient.invalidateQueries({ queryKey: ["scheduled-reports", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const createShare = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<ReportShare>("/reports/share", {
        clientId,
        range: "30d",
        expiresDays: 30,
        whiteLabel: { brandName, logoUrl: "", accentColor: "#2a6bff" },
      });
      return data;
    },
    onSuccess: (data) => {
      setShareUrl(data.url);
      toast("Share link created", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const aiSummary = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<MonthlySummaryResponse>("/ai/reports/monthly-summary", {
        clientId,
        range: "30d",
      });
      return data;
    },
    onSuccess: (data) => {
      setSummary(data);
      toast("Summary generated", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (!clientId) {
    return <EmptyState title="Select a client" description="Choose a client to manage reports." />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-2">
        {TABS.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={cn(
              "rounded-card px-4 py-2 text-sm font-medium",
              tab === t
                ? "bg-accent-royal/20 text-accent-cyan border border-accent-royal/30"
                : "text-text-secondary border border-transparent"
            )}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "Scheduler" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Panel title="Schedule branded PDF">
            <div className="space-y-3 text-sm">
              <input
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                placeholder="White-label brand name"
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
              />
              <input
                value={recipients}
                onChange={(e) => setRecipients(e.target.value)}
                placeholder="Recipients (comma-separated emails)"
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
              />
              <Btn onClick={() => createSchedule.mutate()} disabled={createSchedule.isPending}>
                Create monthly schedule
              </Btn>
              <p className="text-xs text-text-muted">
                PDFs are generated server-side with WeasyPrint and emailed on schedule.
              </p>
            </div>
          </Panel>

          <Panel title="Shareable report link">
            <Btn variant="ghost" onClick={() => createShare.mutate()} disabled={createShare.isPending}>
              Generate white-label link
            </Btn>
            {shareUrl && (
              <p className="mt-3 text-sm break-all text-accent-cyan">{shareUrl}</p>
            )}
          </Panel>

          <Panel title="Active schedules" className="lg:col-span-2">
            {isLoading ? (
              <PanelSkeleton />
            ) : !schedules?.length ? (
              <p className="text-sm text-text-muted">No schedules yet.</p>
            ) : (
              <ul className="space-y-2 text-sm">
                {schedules.map((s) => (
                  <li
                    key={s._id}
                    className="flex flex-wrap justify-between gap-2 rounded-card bg-navy-deep/40 px-3 py-2"
                  >
                    <span>{s.name}</span>
                    <span className="text-text-muted">
                      {s.frequency} · {s.recipients.join(", ") || "no recipients"}
                      {s.nextRunAt && ` · next ${new Date(s.nextRunAt).toLocaleDateString()}`}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      )}

      {tab === "Attribution" && (
        <Panel title="Multi-touch attribution">
          <div className="flex gap-2 mb-4">
            {(["first", "last", "linear"] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setAttrModel(m)}
                className={cn(
                  "rounded-card px-3 py-1.5 text-xs capitalize",
                  attrModel === m ? "bg-accent-royal/20 text-accent-cyan" : "text-text-muted"
                )}
              >
                {m}-touch
              </button>
            ))}
          </div>
          {attrLoading ? (
            <PanelSkeleton />
          ) : !attribution?.credits.length ? (
            <EmptyState title="No attribution data" description="Touches are recorded on form submits and campaigns." />
          ) : (
            <>
              <p className="text-sm text-text-muted mb-3">
                {attribution.totalConversions} conversions · {formatINR(attribution.totalRevenue)} revenue
              </p>
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-text-muted text-left">
                    <th className="pb-2">Channel</th>
                    <th className="pb-2">Source</th>
                    <th className="pb-2 text-right">Credit</th>
                    <th className="pb-2 text-right">Revenue</th>
                  </tr>
                </thead>
                <tbody>
                  {attribution.credits.map((c) => (
                    <tr key={`${c.channel}-${c.source}`} className="border-t border-border-hairline/50">
                      <td className="py-2">{c.channel}</td>
                      <td>{c.source}</td>
                      <td className="text-right">{c.credit.toFixed(2)}</td>
                      <td className="text-right">{formatINR(c.revenue)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </Panel>
      )}

      {tab === "AI Summary" && (
        <Panel title="Summarize this month's performance">
          <p className="text-sm text-text-muted mb-4">
            Generate a client-ready executive summary for reports and emails.
          </p>
          <Btn onClick={() => aiSummary.mutate()} disabled={aiSummary.isPending}>
            {aiSummary.isPending ? "Summarizing…" : "Summarize this month"}
          </Btn>
          {summary && (
            <div className="mt-6 space-y-4 text-sm">
              <p className="whitespace-pre-wrap">{summary.summary}</p>
              {summary.highlights.length > 0 && (
                <div>
                  <p className="font-medium mb-1">Highlights</p>
                  <ul className="list-disc pl-5 space-y-1">
                    {summary.highlights.map((h) => (
                      <li key={h}>{h}</li>
                    ))}
                  </ul>
                </div>
              )}
              {summary.recommendations.length > 0 && (
                <div>
                  <p className="font-medium mb-1">Recommendations</p>
                  <ul className="list-disc pl-5 space-y-1">
                    {summary.recommendations.map((r) => (
                      <li key={r}>{r}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </Panel>
      )}
    </div>
  );
}
