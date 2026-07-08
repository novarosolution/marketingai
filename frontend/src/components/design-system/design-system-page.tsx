"use client";

import { useState } from "react";
import { Btn } from "@/components/ui/btn";
import { Badge } from "@/components/ui/badge";
import { Chip } from "@/components/ui/chip";
import { Select, Textarea } from "@/components/ui/input";
import { FormField, TextField } from "@/components/ui/form-field";
import { Toggle } from "@/components/ui/toggle";
import { Tabs, TabPanel } from "@/components/ui/tabs";
import { Tooltip } from "@/components/ui/tooltip";
import { Modal } from "@/components/ui/modal";
import { Drawer } from "@/components/ui/drawer";
import { useConfirm } from "@/components/ui/modal";
import { ToastStack } from "@/components/ui/toast-stack";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import {
  KpiSkeleton,
  PanelSkeleton,
  ChartSkeleton,
  TableRowSkeleton,
} from "@/components/ui/skeleton";
import { Table, type TableDensity } from "@/components/ui/table";
import { KpiCard } from "@/components/ui/kpi-card";
import { StatTrend } from "@/components/ui/stat-trend";
import { ChartWrapper } from "@/components/ui/chart-wrapper";
import { RangeToggle } from "@/components/ui/range-toggle";
import { CopyFeedback } from "@/components/ui/copy-feedback";
import { Panel } from "@/components/ui/panel";
import { LoadingState } from "@/components/ui/loading-state";
import { ProgressIndicator, StepProgress } from "@/components/ui/progress-indicator";
import {
  ApprovalStatusBadge,
  CampaignStatusBadge,
  DealStatusBadge,
  InvoiceStatusBadge,
  LeadStageBadge,
} from "@/components/ui/status-badge";
import { cn } from "@/lib/cn";
import type { RangeKey } from "@/lib/types";

type DemoRow = { id: string; name: string; stage: string; score: number };

const DEMO_ROWS: DemoRow[] = [
  { id: "1", name: "Acme Retail", stage: "SQL", score: 84 },
  { id: "2", name: "Nova Clinics", stage: "MQL", score: 72 },
  { id: "3", name: "Peak Fitness", stage: "Lead", score: 61 },
];

function Section({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="space-y-4">
      <div>
        <h2 className="type-h2 text-text-primary">{title}</h2>
        {description && <p className="mt-1 type-caption text-text-muted">{description}</p>}
      </div>
      <div className="rounded-card-lg border border-border-hairline bg-navy-base/40 p-5 sm:p-6">
        {children}
      </div>
    </section>
  );
}

function Swatch({ name, className }: { name: string; className: string }) {
  return (
    <div className="space-y-1.5">
      <div className={cn("h-10 rounded-card border border-border-hairline", className)} />
      <p className="type-micro text-text-muted">{name}</p>
    </div>
  );
}

export function DesignSystemPage() {
  const confirm = useConfirm();
  const [tab, setTab] = useState<"overview" | "activity">("overview");
  const [toggleOn, setToggleOn] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [loadingBtn, setLoadingBtn] = useState(false);
  const [showSkeleton, setShowSkeleton] = useState(false);
  const [chartLoading, setChartLoading] = useState(false);
  const [range, setRange] = useState<RangeKey>("30d");
  const [density, setDensity] = useState<TableDensity>("comfortable");
  const [sortKey, setSortKey] = useState("score");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [toasts, setToasts] = useState<{ id: string; message: string; type: "success" | "error" | "info" }[]>([]);
  const [fieldError, setFieldError] = useState<string | undefined>();
  const [demoName, setDemoName] = useState("");

  const pushToast = (type: "success" | "error" | "info", message: string) => {
    const id = String(Date.now());
    setToasts((t) => [...t, { id, type, message }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3200);
  };

  const sortedRows = [...DEMO_ROWS].sort((a, b) => {
    const mul = sortDir === "asc" ? 1 : -1;
    if (sortKey === "name") return a.name.localeCompare(b.name) * mul;
    if (sortKey === "stage") return a.stage.localeCompare(b.stage) * mul;
    return (a.score - b.score) * mul;
  });

  return (
    <div className="mx-auto max-w-5xl space-y-10 pb-16" data-testid="design-system-page">
      <header className="space-y-2 border-b border-divider pb-6">
        <p className="type-eyebrow">Novaro AI</p>
        <h1 className="type-display text-text-primary">Design system</h1>
        <p className="type-body max-w-2xl text-text-muted">
          Shared UI primitives — tokens for color, radius, spacing, and typography. All components inherit from{" "}
          <code className="rounded-sm bg-navy-raised/80 px-1 py-0.5 text-accent-cyan">globals.css</code>.
        </p>
      </header>

      <Section title="Color tokens" description="Semantic palette on navy surfaces">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
          <Swatch name="navy-deep" className="bg-navy-deep" />
          <Swatch name="navy-base" className="bg-navy-base" />
          <Swatch name="navy-raised" className="bg-navy-raised" />
          <Swatch name="accent-royal" className="bg-accent-royal" />
          <Swatch name="accent-cyan" className="bg-accent-cyan" />
          <Swatch name="status-green" className="bg-status-green" />
        </div>
      </Section>

      <Section title="Buttons" description="Primary, ghost, danger — sm / md / lg with loading">
        <div className="flex flex-wrap gap-2">
          <Btn variant="primary">Primary</Btn>
          <Btn variant="ghost">Ghost</Btn>
          <Btn variant="danger">Danger</Btn>
          <Btn variant="primary" size="sm">Small</Btn>
          <Btn variant="primary" size="lg">Large</Btn>
          <Btn
            variant="primary"
            loading={loadingBtn}
            onClick={() => {
              setLoadingBtn(true);
              setTimeout(() => setLoadingBtn(false), 1200);
            }}
          >
            {loadingBtn ? "Saving…" : "Save"}
          </Btn>
        </div>
      </Section>

      <Section title="Form controls" description="Inputs, selects, textarea, validation">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Email" name="demo-email" placeholder="you@agency.com" hint="Used for notifications" />
          <FormField label="Lifecycle stage" name="demo-stage">
            <Select id="demo-stage" defaultValue="lead">
              <option value="lead">Lead</option>
              <option value="mql">MQL</option>
              <option value="sql">SQL</option>
            </Select>
          </FormField>
          <FormField label="Notes" name="demo-notes" className="sm:col-span-2">
            <Textarea id="demo-notes" placeholder="Internal notes…" rows={3} />
          </FormField>
          <div className="sm:col-span-2">
            <TextField
              label="Client name"
              name="demo-name"
              required
              error={fieldError}
              value={demoName}
              onChange={(e) => {
                setDemoName(e.target.value);
                if (e.target.value.trim()) setFieldError(undefined);
              }}
              onBlur={() => {
                if (!demoName.trim()) setFieldError("Enter a client name to continue");
              }}
              placeholder="Required field"
            />
          </div>
        </div>
      </Section>

      <Section title="Toggles & tabs" description="Switch, segmented tabs, date range">
        <div className="space-y-4">
          <Toggle
            checked={toggleOn}
            onChange={setToggleOn}
            label="Email notifications"
            description="Daily briefing and approval alerts"
          />
          <Tabs
            tabs={[
              { id: "overview" as const, label: "Overview", badge: 3 },
              { id: "activity" as const, label: "Activity" },
            ]}
            value={tab}
            onChange={setTab}
          />
          <TabPanel id="tab-overview" labelledBy="tab-overview" hidden={tab !== "overview"} animate>
            <p className="mt-3 type-body text-text-secondary">Overview panel with fade transition.</p>
          </TabPanel>
          <TabPanel id="tab-activity" labelledBy="tab-activity" hidden={tab !== "activity"} animate>
            <p className="mt-3 type-body text-text-secondary">Activity panel content.</p>
          </TabPanel>
          <RangeToggle value={range} onChange={setRange} />
        </div>
      </Section>

      <Section title="Badges & chips" description="Status labels and semantic chips">
        <div className="flex flex-wrap gap-2">
          <Badge>Default</Badge>
          <Badge variant="accent">Accent</Badge>
          <Badge variant="success">Success</Badge>
          <Badge variant="warning">Warning</Badge>
          <Badge variant="danger">Danger</Badge>
          <Badge variant="info">Info</Badge>
          <Badge variant="live" dot>Live</Badge>
          <Chip variant="optimizing" />
          <Chip variant="good" label="On track" />
        </div>
      </Section>

      <Section
        title="Status system"
        description="Domain badges, progress, and async states used across Contacts, Deals, and Invoices"
      >
        <div className="space-y-6">
          <div>
            <p className="mb-2 type-caption text-text-muted">Lead stages</p>
            <div className="flex flex-wrap gap-2">
              <LeadStageBadge stage="lead" />
              <LeadStageBadge stage="mql" />
              <LeadStageBadge stage="sql" />
              <LeadStageBadge stage="customer" />
              <LeadStageBadge stage="lost" />
            </div>
          </div>
          <div>
            <p className="mb-2 type-caption text-text-muted">Deal status</p>
            <div className="flex flex-wrap gap-2">
              <DealStatusBadge status="open" />
              <DealStatusBadge status="open" rotting />
              <DealStatusBadge status="won" />
              <DealStatusBadge status="lost" />
            </div>
          </div>
          <div>
            <p className="mb-2 type-caption text-text-muted">Invoice status</p>
            <div className="flex flex-wrap gap-2">
              <InvoiceStatusBadge status="draft" />
              <InvoiceStatusBadge status="sent" />
              <InvoiceStatusBadge status="paid" />
              <InvoiceStatusBadge status="overdue" />
            </div>
          </div>
          <div>
            <p className="mb-2 type-caption text-text-muted">Campaign & approval</p>
            <div className="flex flex-wrap gap-2">
              <CampaignStatusBadge status="live" />
              <CampaignStatusBadge status="paused" />
              <CampaignStatusBadge status="scheduled" />
              <ApprovalStatusBadge status="pending" />
              <ApprovalStatusBadge status="approved" />
            </div>
          </div>
          <ProgressIndicator value={65} label="Setup completeness" />
          <StepProgress
            steps={[
              { id: "1", label: "Client", done: true },
              { id: "2", label: "Contacts", done: true },
              { id: "3", label: "Pipeline", done: false },
            ]}
          />
          <div className="grid gap-4 lg:grid-cols-3">
            <LoadingState compact message="Loading records…" />
            <EmptyState title="No invoices" description="Solid dashed border — empty data." icon="chart" />
            <ErrorState title="Could not load" description="Red tint — fetch failed." onRetry={() => pushToast("info", "Retried")} />
          </div>
          <div className="flex flex-wrap gap-2">
            <Btn loading>Saving…</Btn>
            <Btn variant="ghost" disabled>
              Disabled
            </Btn>
          </div>
        </div>
      </Section>

      <Section title="Tooltips & copy feedback">
        <div className="flex flex-wrap items-center gap-4">
          <Tooltip content="Approval-gated before any send or spend">
            <Btn variant="ghost" size="sm">Hover me</Btn>
          </Tooltip>
          <CopyFeedback text="Novaro AI design tokens" label="Copy token" />
        </div>
      </Section>

      <Section title="Overlays" description="Modal, drawer, confirm dialog">
        <div className="flex flex-wrap gap-2">
          <Btn variant="ghost" onClick={() => setModalOpen(true)}>Open modal</Btn>
          <Btn variant="ghost" onClick={() => setDrawerOpen(true)}>Open drawer</Btn>
          <Btn
            variant="ghost"
            onClick={async () => {
              const ok = await confirm({
                title: "Delete draft?",
                message: "This cannot be undone.",
                confirmLabel: "Delete",
                variant: "danger",
              });
              pushToast(ok ? "success" : "info", ok ? "Confirmed" : "Cancelled");
            }}
          >
            Confirm dialog
          </Btn>
          <Btn variant="ghost" onClick={() => pushToast("success", "Saved successfully")}>Toast success</Btn>
          <Btn variant="ghost" onClick={() => pushToast("error", "Something failed")}>Toast error</Btn>
        </div>
      </Section>

      <Section title="Feedback states" description="Empty, error, skeletons">
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <EmptyState
              title="No campaigns yet"
              description="Create your first campaign or import from Meta."
              icon="chart"
            />
            <ErrorState title="Load failed" description="Demo error state." onRetry={() => pushToast("info", "Retried")} />
          </div>
          <Btn variant="ghost" size="sm" onClick={() => setShowSkeleton((s) => !s)}>
            {showSkeleton ? "Hide" : "Show"} skeletons
          </Btn>
          {showSkeleton && (
            <div className="grid gap-3 sm:grid-cols-2">
              <KpiSkeleton />
              <PanelSkeleton rows={3} />
              <div className="sm:col-span-2">
                <ChartSkeleton />
              </div>
              <div className="sm:col-span-2">
                <TableRowSkeleton rows={4} />
              </div>
            </div>
          )}
        </div>
      </Section>

      <Section title="Data table" description="Sortable columns, density toggle, mobile cards">
        <div className="mb-4 flex flex-wrap gap-2">
          <Btn
            variant={density === "comfortable" ? "primary" : "ghost"}
            size="sm"
            onClick={() => setDensity("comfortable")}
          >
            Comfortable
          </Btn>
          <Btn
            variant={density === "compact" ? "primary" : "ghost"}
            size="sm"
            onClick={() => setDensity("compact")}
          >
            Compact
          </Btn>
        </div>
        <Table
          columns={[
            { key: "name", header: "Contact", sortable: true, render: (r) => <span className="font-medium text-text-primary">{r.name}</span> },
            { key: "stage", header: "Stage", sortable: true, render: (r) => <Badge variant="muted" size="sm">{r.stage}</Badge> },
            {
              key: "score",
              header: "Score",
              sortable: true,
              sortKey: "score",
              render: (r) => <span className="type-data text-text-primary">{r.score}</span>,
            },
          ]}
          data={sortedRows}
          keyFn={(r) => r.id}
          stickyHeader
          density={density}
          sortKey={sortKey}
          sortDir={sortDir}
          onSortChange={(k, d) => {
            setSortKey(k);
            setSortDir(d);
          }}
        />
      </Section>

      <Section title="KPI & charts" description="Animated KPI cards, stat trends, chart wrapper">
        <div className="grid gap-4 sm:grid-cols-3">
          <KpiCard label="Leads" value={1284} delta={12.4} index={0} />
          <KpiCard label="ROAS" value={3} suffix="×" delta={-4.2} index={1} />
          <StatTrend label="MRR" value="₹4.2L" trend={8.1} size="md" />
        </div>
        <div className="mt-4">
          <Btn variant="ghost" size="sm" className="mb-3" onClick={() => {
            setChartLoading(true);
            setTimeout(() => setChartLoading(false), 900);
          }}>
            Reload chart
          </Btn>
          <ChartWrapper
            title="Channel performance"
            subtitle="Last 30 days · demo placeholder"
            loading={chartLoading}
            footer="Data refreshes every 15 minutes"
          >
            <div className="flex h-48 w-full items-end justify-center gap-3 px-4">
              {[40, 65, 52, 80, 58, 72].map((h, i) => (
                <div
                  key={i}
                  className="w-8 rounded-t-sm bg-gradient-to-t from-accent-royal/40 to-accent-cyan/60"
                  style={{ height: `${h}%` }}
                />
              ))}
            </div>
          </ChartWrapper>
        </div>
      </Section>

      <Section title="Panel surface">
        <Panel title="Glass panel" subtitle="Default section container" padding="md">
          <p className="type-body text-text-secondary">
            Panels use <code className="text-accent-cyan">glass-card</code> with divider headers and consistent padding.
          </p>
        </Panel>
      </Section>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Example modal">
        <p className="type-body text-text-secondary">Modal shell with backdrop blur and scale transition.</p>
        <div className="mt-4 flex justify-end gap-2">
          <Btn variant="ghost" onClick={() => setModalOpen(false)}>Cancel</Btn>
          <Btn variant="primary" onClick={() => { setModalOpen(false); pushToast("success", "Saved"); }}>Save</Btn>
        </div>
      </Modal>

      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)} title="Example drawer" subtitle="Slides from the right">
        <p className="type-body text-text-secondary">Use for detail views — deals, contacts, proposals.</p>
      </Drawer>

      <ToastStack toasts={toasts} onDismiss={(id) => setToasts((t) => t.filter((x) => x.id !== id))} />
    </div>
  );
}
