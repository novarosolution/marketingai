"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  AttributionResult,
  MonthlySummaryResponse,
  Paginated,
  RangeKey,
  ReportShare,
  ScheduledReport,
} from "@/lib/types";
import { formatINR } from "@/lib/format";
import { AnalyzePageShell } from "@/components/analyze/analyze-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { RangeToggle } from "@/components/ui/range-toggle";
import { DownloadReportBtn } from "@/components/ui/download-report-btn";
import { Table } from "@/components/ui/table";
import { useConfirm } from "@/components/ui/modal";
import { AiResultMeta } from "@/components/ai/ai-result-meta";
import { ChartWrapper, LazyDonutChart } from "@/components/ui/chart-wrapper";
import { cn } from "@/lib/cn";

const TABS = ["Scheduler", "Attribution", "AI Summary"] as const;

export function ReportsPage() {
  const { clientId, client } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();

  const [tab, setTab] = useState<(typeof TABS)[number]>("Scheduler");
  const [range, setRange] = useState<RangeKey>("30d");
  const [recipients, setRecipients] = useState("");
  const [brandName, setBrandName] = useState("Novaro AI");
  const [attrModel, setAttrModel] = useState<"first" | "last" | "linear">("linear");
  const [summary, setSummary] = useState<MonthlySummaryResponse | null>(null);
  const [shareUrl, setShareUrl] = useState("");

  const schedulesQ = useQuery({
    queryKey: ["scheduled-reports", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<ScheduledReport>>("/reports/schedules", {
        params: { clientId, pageSize: 20 },
      });
      return data.items;
    },
    enabled: !!clientId && tab === "Scheduler",
  });

  const attributionQ = useQuery({
    queryKey: ["reports-attribution", clientId, attrModel, range],
    queryFn: async () => {
      const { data } = await api.get<AttributionResult>("/analytics/attribution", {
        params: { clientId, model: attrModel, range },
      });
      return data;
    },
    enabled: !!clientId && tab === "Attribution",
  });

  const attrChartData = useMemo(
    () =>
      attributionQ.data?.credits.map((c) => ({
        name: `${c.channel}/${c.source}`,
        value: c.revenue,
      })) ?? [],
    [attributionQ.data?.credits]
  );

  const createSchedule = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<ScheduledReport>("/reports/schedules", {
        clientId,
        name: "Monthly Performance Report",
        frequency: "monthly",
        dayOfMonth: 1,
        recipients: recipients.split(",").map((e) => e.trim()).filter(Boolean),
        range,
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

  const deleteSchedule = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/reports/schedules/${id}`);
    },
    onSuccess: () => {
      toast("Schedule removed", "success");
      queryClient.invalidateQueries({ queryKey: ["scheduled-reports", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const toggleSchedule = useMutation({
    mutationFn: async ({ id, enabled }: { id: string; enabled: boolean }) => {
      await api.patch(`/reports/schedules/${id}`, { enabled });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["scheduled-reports", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const createShare = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<ReportShare>("/reports/share", {
        clientId,
        range,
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
        range,
      });
      return data;
    },
    onSuccess: (data) => {
      setSummary(data);
      toast("Summary generated", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const handleDeleteSchedule = async (id: string, name: string) => {
    const ok = await confirm({
      title: "Delete schedule?",
      message: `"${name}" will stop sending scheduled PDFs.`,
      confirmLabel: "Delete",
    });
    if (ok) deleteSchedule.mutate(id);
  };

  return (
    <AnalyzePageShell
      testId="reports-page"
      title="Reports"
      subtitle="White-label PDF builder, scheduled delivery, and shareable links"
      action={
        clientId && client ? (
          <DownloadReportBtn clientId={clientId} clientName={client.name} range={range} />
        ) : undefined
      }
      toolbar={
        <div className="flex flex-col gap-3 lg:flex-row lg:flex-wrap lg:items-center">
          <div className="inline-flex rounded-full border border-border-hairline bg-navy-deep/60 p-0.5">
            {TABS.map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setTab(t)}
                className={cn(
                  "interactive rounded-full px-3 py-1.5 type-caption",
                  tab === t ? "bg-accent-royal/20 text-text-primary" : "text-text-muted"
                )}
              >
                {t}
              </button>
            ))}
          </div>
          <RangeToggle value={range} onChange={setRange} />
        </div>
      }
    >
      {tab === "Scheduler" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Panel title="Schedule branded PDF">
            <div className="space-y-3 text-sm">
              <input
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                placeholder="White-label brand name"
                data-testid="reports-brand-name"
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
              />
              <input
                value={recipients}
                onChange={(e) => setRecipients(e.target.value)}
                placeholder="Recipients (comma-separated emails)"
                data-testid="reports-recipients"
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
              />
              <Btn
                data-testid="reports-create-schedule"
                onClick={() => createSchedule.mutate()}
                disabled={createSchedule.isPending}
              >
                Create monthly schedule
              </Btn>
              <p className="type-caption text-text-muted">
                PDFs are generated server-side with WeasyPrint and emailed on schedule.
              </p>
            </div>
          </Panel>

          <Panel title="Shareable report link">
            <Btn
              variant="ghost"
              data-testid="reports-share-link"
              onClick={() => createShare.mutate()}
              disabled={createShare.isPending}
            >
              Generate white-label link
            </Btn>
            {shareUrl && (
              <p className="mt-3 text-sm break-all text-accent-cyan" data-testid="reports-share-url">
                {shareUrl}
              </p>
            )}
          </Panel>

          <Panel title="Active schedules" className="lg:col-span-2">
            {schedulesQ.isLoading ? null : schedulesQ.isError ? (
              <QueryError onRetry={() => schedulesQ.refetch()} />
            ) : !schedulesQ.data?.length ? (
              <EmptyState title="No schedules" description="Create a monthly schedule to auto-deliver PDFs." />
            ) : (
              <ul className="space-y-2 text-sm">
                {schedulesQ.data.map((s) => (
                  <li
                    key={s._id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-card bg-navy-deep/40 px-3 py-2"
                  >
                    <span>{s.name}</span>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="type-caption text-text-muted">
                        {s.frequency} · {s.recipients.join(", ") || "no recipients"}
                        {s.nextRunAt && ` · next ${new Date(s.nextRunAt).toLocaleDateString()}`}
                      </span>
                      <Btn
                        variant="ghost"
                        onClick={() => toggleSchedule.mutate({ id: s._id, enabled: !s.enabled })}
                      >
                        {s.enabled ? "Pause" : "Enable"}
                      </Btn>
                      <Btn variant="ghost" onClick={() => handleDeleteSchedule(s._id, s.name)}>
                        Delete
                      </Btn>
                    </div>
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
                  "rounded-full px-3 py-1.5 type-caption capitalize",
                  attrModel === m ? "bg-accent-royal/20 text-accent-cyan" : "text-text-muted"
                )}
              >
                {m}-touch
              </button>
            ))}
          </div>
          {attributionQ.isLoading ? (
            <ChartWrapper loading />
          ) : attributionQ.isError ? (
            <QueryError onRetry={() => attributionQ.refetch()} />
          ) : !attributionQ.data?.credits.length ? (
            <EmptyState title="No attribution data" description="Touches are recorded on form submits and campaigns." />
          ) : (
            <>
              <p className="type-body text-text-muted mb-4">
                {attributionQ.data.totalConversions} conversions · {formatINR(attributionQ.data.totalRevenue)} revenue
              </p>
              {attrChartData.length > 0 && (
                <ChartWrapper title="Revenue credit" subtitle="By channel / source" className="mb-4">
                  <LazyDonutChart data={attrChartData} />
                </ChartWrapper>
              )}
              <Table
                data={attributionQ.data.credits}
                keyFn={(c) => `${c.channel}-${c.source}`}
                columns={[
                  { key: "channel", header: "Channel", render: (c) => c.channel },
                  { key: "source", header: "Source", render: (c) => c.source },
                  { key: "credit", header: "Credit", render: (c) => c.credit.toFixed(2) },
                  { key: "revenue", header: "Revenue", render: (c) => formatINR(c.revenue) },
                ]}
              />
            </>
          )}
        </Panel>
      )}

      {tab === "AI Summary" && (
        <Panel title="Summarize this month's performance">
          <p className="type-body text-text-muted mb-4">
            Generate a client-ready executive summary for reports and emails.
          </p>
          <Btn data-testid="reports-ai-summary" onClick={() => aiSummary.mutate()} disabled={aiSummary.isPending}>
            {aiSummary.isPending ? "Summarizing…" : "Summarize this month"}
          </Btn>
          {summary && (
            <div className="mt-6 space-y-4 text-sm" data-testid="reports-ai-result">
              <AiResultMeta
                modelProvider="AI"
                feedback={{ content: summary.summary, feature: "reports", prompt: "Monthly executive summary", clientId }}
              />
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
    </AnalyzePageShell>
  );
}
