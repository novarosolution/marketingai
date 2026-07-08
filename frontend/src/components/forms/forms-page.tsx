"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Reorder, useDragControls } from "framer-motion";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { usePermissions } from "@/hooks/use-permissions";
import type {
  Contact,
  ContextUsedSummary,
  FormCopyResponse,
  FormField,
  FormFieldType,
  FormStats,
  LeadForm,
  Paginated,
} from "@/lib/types";
import { formatShortDate } from "@/lib/format";
import { GrowPageShell } from "@/components/grow/grow-page-shell";
import { Panel } from "@/components/ui/panel";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { Btn } from "@/components/ui/btn";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { QueryError } from "@/components/ui/query-error";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { KpiCard } from "@/components/ui/kpi-card";
import { Table } from "@/components/ui/table";
import { Pagination } from "@/components/ui/pagination";
import { useConfirm } from "@/components/ui/modal";
import { cn } from "@/lib/cn";

type FormTab = "builder" | "embed" | "submissions";

const FIELD_TYPES: FormFieldType[] = [
  "text",
  "email",
  "phone",
  "textarea",
  "select",
  "checkbox",
  "consent",
];

function newField(type: FormFieldType): FormField {
  const id = `f_${Date.now().toString(36)}`;
  const name = type === "consent" ? "consent" : `field_${id.slice(-4)}`;
  return {
    id,
    type,
    label: type.charAt(0).toUpperCase() + type.slice(1),
    name,
    required: type !== "checkbox",
    placeholder: "",
    options: type === "select" ? ["Option 1", "Option 2"] : [],
  };
}

function FieldRow({
  field,
  selected,
  onSelect,
  onChange,
  onRemove,
}: {
  field: FormField;
  selected: boolean;
  onSelect: () => void;
  onChange: (f: FormField) => void;
  onRemove: () => void;
}) {
  const controls = useDragControls();

  return (
    <Reorder.Item
      value={field}
      dragListener={false}
      dragControls={controls}
      className={cn(
        "rounded-card border bg-navy-deep/50 p-3",
        selected ? "border-accent-cyan/50 ring-1 ring-accent-cyan/30" : "border-border-hairline"
      )}
    >
      <div className="flex items-center gap-2">
        <button
          type="button"
          onPointerDown={(e) => controls.start(e)}
          className="cursor-grab touch-none px-1 text-text-muted hover:text-text-primary"
          aria-label="Drag to reorder"
        >
          ⠿
        </button>
        <button type="button" onClick={onSelect} className="flex-1 text-left">
          <span className="text-xs uppercase text-text-muted">{field.type}</span>
          <p className="font-medium text-text-primary">{field.label}</p>
        </button>
        <button
          type="button"
          onClick={onRemove}
          className="text-xs text-text-muted hover:text-status-red"
        >
          Remove
        </button>
      </div>
      {selected && (
        <div className="mt-3 space-y-2 border-t border-border-hairline pt-3">
          <input
            value={field.label}
            onChange={(e) => onChange({ ...field, label: e.target.value })}
            placeholder="Label"
            className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm"
          />
          <input
            value={field.name}
            onChange={(e) => onChange({ ...field, name: e.target.value })}
            placeholder="Field name (key)"
            className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm"
          />
          {field.type !== "consent" && (
            <input
              value={field.placeholder}
              onChange={(e) => onChange({ ...field, placeholder: e.target.value })}
              placeholder="Placeholder"
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm"
            />
          )}
          <label className="flex items-center gap-2 text-xs text-text-muted">
            <input
              type="checkbox"
              checked={field.required}
              onChange={(e) => onChange({ ...field, required: e.target.checked })}
            />
            Required
          </label>
        </div>
      )}
    </Reorder.Item>
  );
}

export function FormsPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { canWrite, canManage } = usePermissions();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [fields, setFields] = useState<FormField[]>([]);
  const [selectedFieldId, setSelectedFieldId] = useState<string | null>(null);
  const [consentText, setConsentText] = useState("");
  const [exitEnabled, setExitEnabled] = useState(false);
  const [aiContextUsed, setAiContextUsed] = useState<ContextUsedSummary | null>(null);
  const [lastFormAiOutput, setLastFormAiOutput] = useState("");
  const [tab, setTab] = useState<FormTab>("builder");
  const [search, setSearch] = useState("");
  const [subPage, setSubPage] = useState(1);
  const debouncedSearch = useDebouncedValue(search, 300);

  const {
    data: forms,
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ["forms", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<LeadForm>>("/forms", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const filteredForms = useMemo(() => {
    if (!forms) return [];
    if (!debouncedSearch) return forms;
    const q = debouncedSearch.toLowerCase();
    return forms.filter((f) => f.name.toLowerCase().includes(q));
  }, [forms, debouncedSearch]);

  const loadForm = useCallback((form: LeadForm) => {
    setSelectedId(form._id);
    setFields(form.fields);
    setConsentText(form.settings.consentText);
    setExitEnabled(form.settings.exitIntentEnabled);
    setSelectedFieldId(null);
    setSubPage(1);
  }, []);

  const selected = forms?.find((f) => f._id === selectedId) ?? null;

  useEffect(() => {
    if (forms?.length && !selectedId) {
      loadForm(forms[0]);
    }
  }, [forms, selectedId, loadForm]);

  const { data: stats, isLoading: statsLoading } = useQuery({
    queryKey: ["form-stats", selectedId],
    queryFn: async () => {
      const { data } = await api.get<FormStats>(`/forms/${selectedId}/stats`);
      return data;
    },
    enabled: !!selectedId && (tab === "submissions" || tab === "embed"),
  });

  const submissionTag = selected?.settings?.tags?.[0];

  const { data: submissions, isLoading: subsLoading } = useQuery({
    queryKey: ["form-submissions", clientId, selectedId, submissionTag, subPage],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Contact>>("/contacts", {
        params: {
          clientId,
          page: subPage,
          pageSize: 10,
          ...(submissionTag ? { tag: submissionTag } : { q: selected?.name }),
        },
      });
      return data;
    },
    enabled: !!clientId && !!selectedId && tab === "submissions",
  });

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!selected) return;
      const { data } = await api.patch<LeadForm>(`/forms/${selected._id}`, {
        fields,
        settings: {
          ...selected.settings,
          consentText,
          exitIntentEnabled: exitEnabled,
        },
      });
      return data;
    },
    onSuccess: () => {
      toast("Form saved", "success");
      queryClient.invalidateQueries({ queryKey: ["forms", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const aiMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<FormCopyResponse>("/ai/forms/write-copy", {
        clientId,
        formId: selected?._id,
        name: selected?.name,
        fieldLabels: fields.map((f) => f.label),
      });
      return data;
    },
    onSuccess: (data) => {
      setFields((prev) =>
        prev.map((f) => ({
          ...f,
          placeholder: data.fieldPlaceholders[f.name] ?? f.placeholder,
        }))
      );
      if (data.consentText) setConsentText(data.consentText);
      setAiContextUsed(data.contextUsed ?? null);
      setLastFormAiOutput(
        [
          data.consentText,
          ...Object.entries(data.fieldPlaceholders || {}).map(([k, v]) => `${k}: ${v}`),
        ]
          .filter(Boolean)
          .join("\n")
      );
      toast("AI copy applied", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<LeadForm>("/forms", {
        clientId,
        name: "New lead form",
        fields: [newField("text"), newField("email"), newField("phone"), newField("consent")],
        settings: { tags: ["form-lead"] },
      });
      return data;
    },
    onSuccess: (data) => {
      toast("Form created", "success");
      queryClient.invalidateQueries({ queryKey: ["forms", clientId] });
      loadForm(data);
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const deleteMutation = useMutation({
    mutationFn: async (formId: string) => {
      await api.delete(`/forms/${formId}`);
    },
    onSuccess: () => {
      toast("Form deleted", "success");
      setSelectedId(null);
      queryClient.invalidateQueries({ queryKey: ["forms", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const updateField = (updated: FormField) => {
    setFields((prev) => prev.map((f) => (f.id === updated.id ? updated : f)));
  };

  const handleDelete = async () => {
    if (!selected) return;
    const ok = await confirm({
      title: "Delete form?",
      message: `"${selected.name}" and its embed code will be permanently removed.`,
      confirmLabel: "Delete",
      variant: "danger",
    });
    if (ok) deleteMutation.mutate(selected._id);
  };

  const copyEmbed = async () => {
    if (!selected?.embedCode) return;
    await navigator.clipboard.writeText(selected.embedCode);
    toast("Embed code copied", "success");
  };

  const tabButtons: { id: FormTab; label: string }[] = [
    { id: "builder", label: "Builder" },
    { id: "embed", label: "Embed" },
    { id: "submissions", label: "Submissions" },
  ];

  return (
    <GrowPageShell
      testId="forms-page"
      title="Lead forms"
      subtitle="Form builder, public embed, submissions, and per-form conversion stats"
      action={
        canWrite ? (
          <div className="flex flex-wrap gap-2">
            <Btn variant="ghost" size="sm" onClick={() => createMutation.mutate()}>
              + New form
            </Btn>
            {tab === "builder" && (
              <>
                <Btn
                  variant="ghost"
                  size="sm"
                  data-testid="form-ai-copy"
                  onClick={() => aiMutation.mutate()}
                  disabled={!selected || aiMutation.isPending}
                >
                  {aiMutation.isPending ? "Writing…" : "✨ Write copy"}
                </Btn>
                <Btn size="sm" onClick={() => saveMutation.mutate()} disabled={!selected}>
                  Save
                </Btn>
              </>
            )}
            {canManage && selected && (
              <Btn variant="danger" size="sm" onClick={handleDelete}>
                Delete
              </Btn>
            )}
          </div>
        ) : undefined
      }
      toolbar={
        <ListToolbar
          search={search}
          onSearchChange={setSearch}
          searchPlaceholder="Search forms…"
          testId="forms-search"
        />
      }
    >
      <div className="flex flex-wrap gap-1 border-b border-border-hairline pb-3">
        {tabButtons.map((t) => (
          <button
            key={t.id}
            type="button"
            data-testid={`forms-tab-${t.id}`}
            onClick={() => setTab(t.id)}
            className={cn(
              "interactive rounded-full px-3 py-1.5 type-caption",
              tab === t.id
                ? "bg-accent-royal/20 text-text-primary"
                : "text-text-muted hover:text-text-secondary"
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      <Panel title={selected?.name ?? "Forms"} subtitle="Drag fields · DPDP consent · embed anywhere">
        <ContextUsedExpander contextUsed={aiContextUsed} className="mb-4" />
        {lastFormAiOutput && (
          <AiFeedbackBar content={lastFormAiOutput} feature="generic" clientId={clientId} className="mb-4" />
        )}
        {isLoading ? (
          <PanelSkeleton />
        ) : isError ? (
          <QueryError onRetry={() => refetch()} />
        ) : !forms?.length ? (
          <ModuleEmptyState
            preset="forms-empty"
            action={canWrite ? <Btn variant="primary" onClick={() => createMutation.mutate()}>Create form</Btn> : undefined}
          />
        ) : (
          <>
            <div className="mb-4 flex flex-wrap gap-2">
              {filteredForms.map((f) => (
                <button
                  key={f._id}
                  type="button"
                  onClick={() => loadForm(f)}
                  className={cn(
                    "rounded-full border px-3 py-1 text-xs transition-colors",
                    selected?._id === f._id
                      ? "border-accent-cyan text-accent-cyan"
                      : "border-border-hairline text-text-muted hover:border-accent-cyan/40"
                  )}
                >
                  {f.name}
                </button>
              ))}
            </div>

            {tab === "builder" && (
              <div className="grid gap-6 lg:grid-cols-2">
                <div>
                  {canWrite && (
                    <div className="mb-2 flex flex-wrap gap-1">
                      {FIELD_TYPES.map((t) => (
                        <Btn
                          key={t}
                          variant="ghost"
                          className="text-[10px] px-2 py-1"
                          onClick={() => setFields((prev) => [...prev, newField(t)])}
                        >
                          + {t}
                        </Btn>
                      ))}
                    </div>
                  )}
                  <Reorder.Group axis="y" values={fields} onReorder={setFields} className="space-y-2">
                    {fields.map((field) => (
                      <FieldRow
                        key={field.id}
                        field={field}
                        selected={selectedFieldId === field.id}
                        onSelect={() => setSelectedFieldId(field.id)}
                        onChange={updateField}
                        onRemove={() =>
                          setFields((prev) => prev.filter((f) => f.id !== field.id))
                        }
                      />
                    ))}
                  </Reorder.Group>
                  <div className="mt-4 space-y-3 rounded-card border border-border-hairline p-3">
                    <p className="text-[10px] font-semibold uppercase text-text-muted">DPDP / Exit intent</p>
                    <textarea
                      value={consentText}
                      onChange={(e) => setConsentText(e.target.value)}
                      rows={3}
                      disabled={!canWrite}
                      className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-xs"
                      placeholder="Consent text (DPDP Act 2023)"
                    />
                    <label className="flex items-center gap-2 text-xs text-text-muted">
                      <input
                        type="checkbox"
                        checked={exitEnabled}
                        disabled={!canWrite}
                        onChange={(e) => setExitEnabled(e.target.checked)}
                      />
                      Enable exit-intent popup on landing pages
                    </label>
                  </div>
                </div>
                <div className="text-sm text-text-muted">
                  <p className="font-semibold text-text-primary">Preview fields</p>
                  <ul className="mt-2 space-y-2">
                    {fields.map((f) => (
                      <li key={f.id} className="rounded-card border border-border-hairline px-3 py-2 text-xs">
                        {f.label}
                        {f.required && <span className="text-status-red"> *</span>}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}

            {tab === "embed" && (
              <div className="space-y-4">
                {statsLoading ? (
                  <PanelSkeleton rows={1} />
                ) : stats ? (
                  <div className="grid gap-3 sm:grid-cols-2">
                    <KpiCard label="Total submissions" value={stats.submissionCount} index={0} />
                    <KpiCard label="Leads this month" value={stats.leadsThisMonth} index={1} />
                  </div>
                ) : null}
                <div>
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold uppercase text-text-muted">Public embed code</p>
                    <Btn variant="ghost" size="sm" onClick={copyEmbed} disabled={!selected?.embedCode}>
                      Copy
                    </Btn>
                  </div>
                  <pre
                    className="overflow-x-auto rounded-card border border-border-hairline bg-navy-deep/60 p-3 text-[11px] text-text-secondary whitespace-pre-wrap"
                    data-testid="form-embed-code"
                  >
                    {selected?.embedCode || "Save form to generate embed code"}
                  </pre>
                </div>
              </div>
            )}

            {tab === "submissions" && (
              <div className="space-y-4">
                {statsLoading ? (
                  <PanelSkeleton rows={1} />
                ) : stats ? (
                  <div className="grid gap-3 sm:grid-cols-3">
                    <KpiCard label="Total submissions" value={stats.submissionCount} index={0} />
                    <KpiCard label="Leads this month" value={stats.leadsThisMonth} index={1} />
                    <KpiCard
                      label="Conversion rate"
                      value={
                        stats.submissionCount > 0
                          ? Math.round((stats.leadsThisMonth / stats.submissionCount) * 100)
                          : 0
                      }
                      suffix="%"
                      index={2}
                    />
                  </div>
                ) : null}
                {subsLoading ? (
                  <PanelSkeleton rows={3} />
                ) : (
                  <>
                    <Table<Contact>
                      data={submissions?.items ?? []}
                      keyFn={(c) => c._id}
                      stickyHeader
                      emptyMessage="No submissions yet — publish your form or embed to start collecting leads."
                      columns={[
                        { key: "name", header: "Name", render: (c) => c.name },
                        { key: "email", header: "Email", render: (c) => c.email ?? "—" },
                        { key: "source", header: "Source", render: (c) => c.source ?? "—" },
                        {
                          key: "created",
                          header: "Submitted",
                          render: (c) => formatShortDate(c.createdAt),
                        },
                      ]}
                    />
                    {submissions && submissions.total > 10 && (
                      <Pagination
                        page={subPage}
                        pageSize={10}
                        total={submissions.total}
                        onPageChange={setSubPage}
                      />
                    )}
                  </>
                )}
              </div>
            )}
          </>
        )}
      </Panel>
    </GrowPageShell>
  );
}
