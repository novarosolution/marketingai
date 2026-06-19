"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { ReadinessChecklist, ReadinessItem, ReadinessStatus } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { useAuth } from "@/contexts/auth-context";
import { cn } from "@/lib/cn";

const STATUS_BADGE: Record<ReadinessStatus, BadgeVariant> = {
  done: "success",
  missing: "danger",
  partial: "warning",
};

const STATUS_LABEL: Record<ReadinessStatus, string> = {
  done: "Done",
  missing: "Missing",
  partial: "Partial",
};

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Btn
      variant="ghost"
      size="sm"
      onClick={async () => {
        await navigator.clipboard.writeText(text);
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      }}
    >
      {copied ? "Copied" : "Copy URL"}
    </Btn>
  );
}

function ItemRow({ item }: { item: ReadinessItem }) {
  return (
    <div
      className="flex flex-col gap-2 border-b border-divider py-3 last:border-0 sm:flex-row sm:items-start sm:justify-between"
      data-testid={`readiness-item-${item.id}`}
    >
      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="type-body font-medium text-text-primary">{item.label}</span>
          <Badge variant={STATUS_BADGE[item.status]} size="sm">
            {STATUS_LABEL[item.status]}
          </Badge>
          {item.liveMock && (
            <Badge variant="muted" size="sm">
              {item.liveMock}
            </Badge>
          )}
        </div>
        {item.detail && <p className="type-caption text-text-muted">{item.detail}</p>}
      </div>
      <div className="flex shrink-0 flex-wrap items-center gap-2">
        {item.dashboardUrl && (
          <a
            href={item.dashboardUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="type-caption text-accent-cyan hover:underline"
          >
            Get key
          </a>
        )}
        {item.fixHref && (
          <Link href={item.fixHref}>
            <Btn variant="ghost" size="sm">
              {item.fixLabel ?? "Fix"}
            </Btn>
          </Link>
        )}
      </div>
    </div>
  );
}

function SectionPanel({
  title,
  scorePct,
  items,
  hideDone,
}: {
  title: string;
  scorePct: number;
  items: ReadinessItem[];
  hideDone: boolean;
}) {
  const visible = hideDone ? items.filter((i) => i.status !== "done") : items;
  if (hideDone && visible.length === 0) return null;
  return (
    <Panel
      title={title}
      subtitle={`${scorePct}% complete`}
      action={
        <Badge variant={scorePct >= 85 ? "success" : scorePct >= 55 ? "warning" : "danger"}>
          {scorePct}%
        </Badge>
      }
    >
      {visible.map((item) => (
        <ItemRow key={item.id} item={item} />
      ))}
    </Panel>
  );
}

function formatTimestamp(iso: string | null | undefined) {
  if (!iso) return "Never received";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "Never received";
  return d.toLocaleString();
}

function ProgressRing({ pct, className }: { pct: number; className?: string }) {
  const r = 54;
  const c = 2 * Math.PI * r;
  const offset = c - (pct / 100) * c;
  const color =
    pct >= 85 ? "var(--status-green)" : pct >= 55 ? "var(--accent-cyan)" : "var(--status-red)";

  return (
    <svg viewBox="0 0 120 120" className={cn("h-28 w-28", className)} aria-hidden>
      <circle
        cx="60"
        cy="60"
        r={r}
        fill="none"
        stroke="var(--divider)"
        strokeWidth="8"
      />
      <circle
        cx="60"
        cy="60"
        r={r}
        fill="none"
        stroke={color}
        strokeWidth="8"
        strokeLinecap="round"
        strokeDasharray={c}
        strokeDashoffset={offset}
        transform="rotate(-90 60 60)"
      />
    </svg>
  );
}

export function ReadinessPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [missingOnly, setMissingOnly] = useState(false);
  const [runTests, setRunTests] = useState(false);

  const { data, isLoading, isError, isFetching, refetch } = useQuery({
    queryKey: ["readiness-checklist", runTests],
    queryFn: async () => {
      const { data: checklist } = await api.get<ReadinessChecklist>("/readiness/checklist", {
        params: { runTests },
      });
      return checklist;
    },
    enabled: user?.role === "founder",
  });

  const readyColor = useMemo(() => {
    const pct = data?.readyPct ?? 0;
    if (pct >= 85) return "text-status-green";
    if (pct >= 55) return "text-accent-cyan";
    return "text-status-red";
  }, [data?.readyPct]);

  if (user?.role !== "founder") {
    return (
      <EmptyState title="Founders only" description="Setup & readiness is visible to founders only." />
    );
  }

  if (isLoading) {
    return (
      <div className="space-y-6" data-testid="readiness-page">
        <PanelSkeleton rows={10} />
      </div>
    );
  }

  if (isError) {
    return <QueryError onRetry={() => refetch()} />;
  }

  const hideDone = missingOnly;

  return (
    <div className="space-y-6" data-testid="readiness-page">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="type-h1 text-text-primary">Setup &amp; readiness</h1>
          <p className="mt-1 type-body text-text-muted">
            Live checklist — what&apos;s still missing before full production launch
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 rounded-card border border-border-hairline px-3 py-2 type-caption">
            <input
              type="checkbox"
              checked={missingOnly}
              onChange={(e) => setMissingOnly(e.target.checked)}
              data-testid="readiness-missing-filter"
            />
            Show only missing
          </label>
          <Btn
            variant="ghost"
            size="sm"
            disabled={isFetching}
            data-testid="readiness-refresh"
            onClick={() => {
              setRunTests(true);
              void refetch();
              void queryClient.invalidateQueries({ queryKey: ["readiness-checklist"] });
            }}
          >
            {isFetching ? "Refreshing…" : "Refresh"}
          </Btn>
        </div>
      </div>

      {data && (
        <>
          <Panel className="border-accent-royal/20">
            <div className="flex flex-col items-center gap-4 py-4 sm:flex-row sm:justify-center sm:gap-8">
              <div className="relative flex items-center justify-center">
                <ProgressRing pct={data.readyPct} />
                <span
                  className={cn(
                    "absolute font-heading text-2xl font-bold",
                    readyColor
                  )}
                  data-testid="readiness-score"
                >
                  {data.readyPct}%
                </span>
              </div>
              <div className="text-center sm:text-left">
                <p className="type-micro uppercase tracking-widest text-text-muted">
                  Ready to launch
                </p>
                <p className="mt-1 type-h2 text-text-primary">
                  {data.readyPct >= 85
                    ? "Production ready"
                    : data.readyPct >= 55
                      ? "Almost there"
                      : "Setup in progress"}
                </p>
                <p className="mt-2 type-caption text-text-muted">
                  ENV={data.env} · Generated {new Date(data.generatedAt).toLocaleString()}
                </p>
                {data.testsMessage && (
                  <p className="mt-1 type-caption text-text-secondary">{data.testsMessage}</p>
                )}
              </div>
            </div>
          </Panel>

          <SectionPanel
            title={data.coreConfig.title}
            scorePct={data.coreConfig.scorePct}
            items={data.coreConfig.items}
            hideDone={hideDone}
          />

          <SectionPanel
            title={data.aiProviders.title}
            scorePct={data.aiProviders.scorePct}
            items={data.aiProviders.items}
            hideDone={hideDone}
          />

          <SectionPanel
            title={data.marketingProviders.title}
            scorePct={data.marketingProviders.scorePct}
            items={data.marketingProviders.items}
            hideDone={hideDone}
          />

          {(!hideDone || data.webhooks.some((w) => w.status !== "done")) && (
            <Panel title="Webhooks" subtitle="Register these URLs with each provider">
              <div className="space-y-4">
                {data.webhooks
                  .filter((w) => !hideDone || w.status !== "done")
                  .map((wh) => (
                    <div
                      key={wh.id}
                      className="surface-card rounded-card p-4"
                      data-testid={`webhook-${wh.id}`}
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="type-body font-medium">{wh.label}</span>
                        <Badge variant={STATUS_BADGE[wh.status]} size="sm">
                          {STATUS_LABEL[wh.status]}
                        </Badge>
                        <span className="type-caption text-text-muted">{wh.method}</span>
                      </div>
                      <p className="mt-1 font-mono type-caption text-text-secondary break-all">
                        {wh.url}
                      </p>
                      {wh.verification && (
                        <p className="mt-1 type-caption text-text-muted">{wh.verification}</p>
                      )}
                      <div className="mt-2 flex flex-wrap items-center gap-3">
                        <CopyButton text={wh.url} />
                        <span className="type-caption text-text-muted">
                          Last received: {formatTimestamp(wh.lastReceivedAt)}
                        </span>
                      </div>
                    </div>
                  ))}
              </div>
            </Panel>
          )}

          {(!hideDone || data.clients.some((c) => c.status !== "done")) && (
            <Panel title="Client profile completeness" subtitle="Per-client setup status">
              <div className="space-y-3">
                {data.clients
                  .filter((c) => !hideDone || c.status !== "done")
                  .map((client) => (
                    <div
                      key={client.clientId}
                      className="flex flex-col gap-2 border-b border-divider py-3 last:border-0 sm:flex-row sm:items-center sm:justify-between"
                      data-testid={`client-readiness-${client.clientId}`}
                    >
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="type-body font-medium">{client.name}</span>
                          <Badge variant={STATUS_BADGE[client.status]} size="sm">
                            {STATUS_LABEL[client.status]}
                          </Badge>
                          <span className="type-body font-heading">{client.completenessPct}%</span>
                        </div>
                        <div className="mt-1 flex flex-wrap gap-1">
                          {Object.entries(client.breakdown).map(([key, st]) => (
                            <Badge key={key} variant={STATUS_BADGE[st as ReadinessStatus]} size="sm">
                              {key}
                            </Badge>
                          ))}
                        </div>
                      </div>
                      <Link href={client.fixHref}>
                        <Btn variant="ghost" size="sm">
                          Finish setup
                        </Btn>
                      </Link>
                    </div>
                  ))}
                {data.clients.length === 0 && (
                  <EmptyState
                    title="No clients"
                    description="Create a client via the setup wizard to track profile completeness."
                    action={
                      <Link href="/clients/setup">
                        <Btn variant="primary" size="sm">
                          Setup wizard
                        </Btn>
                      </Link>
                    }
                    className="py-6"
                  />
                )}
              </div>
            </Panel>
          )}

          <SectionPanel
            title={data.production.title}
            scorePct={data.production.scorePct}
            items={data.production.items}
            hideDone={hideDone}
          />
        </>
      )}
    </div>
  );
}
