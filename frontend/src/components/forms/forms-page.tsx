"use client";

import { useCallback, useEffect, useState } from "react";
import { Reorder, useDragControls } from "framer-motion";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  FormCopyResponse,
  FormField,
  FormFieldType,
  LeadForm,
  Paginated,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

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
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [fields, setFields] = useState<FormField[]>([]);
  const [selectedFieldId, setSelectedFieldId] = useState<string | null>(null);
  const [consentText, setConsentText] = useState("");
  const [exitEnabled, setExitEnabled] = useState(false);

  const { data: forms, isLoading } = useQuery({
    queryKey: ["forms", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<LeadForm>>("/forms", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const loadForm = useCallback((form: LeadForm) => {
    setSelectedId(form._id);
    setFields(form.fields);
    setConsentText(form.settings.consentText);
    setExitEnabled(form.settings.exitIntentEnabled);
    setSelectedFieldId(null);
  }, []);

  const selected = forms?.find((f) => f._id === selectedId) ?? null;

  useEffect(() => {
    if (forms?.length && !selectedId) {
      loadForm(forms[0]);
    }
  }, [forms, selectedId, loadForm]);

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
    onError: (e) => toast(getErrorMessage(e)),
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
      toast("AI copy applied", "success");
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<LeadForm>("/forms", {
        clientId,
        name: "New lead form",
        fields: [newField("text"), newField("email"), newField("phone"), newField("consent")],
        settings: {},
      });
      return data;
    },
    onSuccess: (data) => {
      toast("Form created", "success");
      queryClient.invalidateQueries({ queryKey: ["forms", clientId] });
      loadForm(data);
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const updateField = (updated: FormField) => {
    setFields((prev) => prev.map((f) => (f.id === updated.id ? updated : f)));
  };

  if (!clientId) {
    return (
      <EmptyState title="No client selected" description="Pick a client to manage forms." />
    );
  }

  return (
    <div className="space-y-6" data-testid="forms-page">
      <Panel
        title="Form builder"
        subtitle="Drag fields to reorder · DPDP consent · embed on any site"
        action={
          <div className="flex flex-wrap gap-2">
            <Btn variant="ghost" className="text-xs" onClick={() => createMutation.mutate()}>
              + New form
            </Btn>
            <Btn
              variant="ghost"
              className="text-xs"
              data-testid="form-ai-copy"
              onClick={() => aiMutation.mutate()}
              disabled={!selected || aiMutation.isPending}
            >
              {aiMutation.isPending ? "Writing…" : "✨ Write copy"}
            </Btn>
            <Btn className="text-xs" onClick={() => saveMutation.mutate()} disabled={!selected}>
              Save
            </Btn>
          </div>
        }
      >
        {isLoading ? (
          <PanelSkeleton />
        ) : !forms?.length ? (
          <EmptyState
            title="No forms yet"
            description="Create a lead capture form for this client."
            action={
              <Btn onClick={() => createMutation.mutate()}>Create form</Btn>
            }
          />
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <div>
              <div className="mb-3 flex flex-wrap gap-2">
                {forms.map((f) => (
                  <button
                    key={f._id}
                    type="button"
                    onClick={() => loadForm(f)}
                    className={cn(
                      "rounded-full border px-3 py-1 text-xs",
                      selected?._id === f._id
                        ? "border-accent-cyan text-accent-cyan"
                        : "border-border-hairline text-text-muted"
                    )}
                  >
                    {f.name}
                  </button>
                ))}
              </div>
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
                  className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-xs"
                  placeholder="Consent text (DPDP Act 2023)"
                />
                <label className="flex items-center gap-2 text-xs text-text-muted">
                  <input
                    type="checkbox"
                    checked={exitEnabled}
                    onChange={(e) => setExitEnabled(e.target.checked)}
                  />
                  Enable exit-intent popup on landing pages
                </label>
              </div>
            </div>
            <div>
              <p className="mb-2 text-xs font-semibold uppercase text-text-muted">Embed code</p>
              <pre className="overflow-x-auto rounded-card border border-border-hairline bg-navy-deep/60 p-3 text-[11px] text-text-secondary whitespace-pre-wrap">
                {selected?.embedCode || "Save form to generate embed code"}
              </pre>
              {selected && (
                <p className="mt-3 text-xs text-accent-cyan">
                  Public page example: /p/your-slug (link a form block in landing page builder)
                </p>
              )}
            </div>
          </div>
        )}
      </Panel>
    </div>
  );
}
