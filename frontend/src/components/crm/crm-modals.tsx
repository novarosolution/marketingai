"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  Contact,
  ContactFieldDefinition,
  ContactFieldType,
  ContactImportResult,
  DuplicateGroup,
  ImportPreview,
  LifecycleStage,
} from "@/lib/types";
import { Modal } from "@/components/ui/modal";
import { Btn } from "@/components/ui/btn";
import { Select, Input } from "@/components/ui/input";
import { FormField } from "@/components/ui/form-field";

const CRM_FIELDS = [
  { key: "name", label: "Name" },
  { key: "email", label: "Email" },
  { key: "phone", label: "Phone" },
  { key: "whatsapp", label: "WhatsApp" },
  { key: "source", label: "Source" },
  { key: "tags", label: "Tags" },
  { key: "lifecycleStage", label: "Lifecycle stage" },
];

const STAGES: LifecycleStage[] = ["lead", "mql", "sql", "customer", "lost"];

export function CreateContactModal({
  open,
  onClose,
  clientId,
}: {
  open: boolean;
  onClose: () => void;
  clientId: string;
}) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [stage, setStage] = useState<LifecycleStage>("lead");

  useEffect(() => {
    if (!open) {
      setName("");
      setEmail("");
      setPhone("");
      setStage("lead");
    }
  }, [open]);

  const createMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<Contact>("/contacts", {
        clientId,
        name: name.trim(),
        email: email.trim(),
        phone: phone.trim(),
        whatsapp: phone.trim(),
        lifecycleStage: stage,
        source: "manual",
      });
      return data;
    },
    onSuccess: () => {
      toast("Contact created", "success");
      queryClient.invalidateQueries({ queryKey: ["contacts"] });
      onClose();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  return (
    <Modal open={open} onClose={onClose} title="Add contact">
      <div className="space-y-4 text-sm">
        <FormField label="Name" name="name" required>
          <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Full name" />
        </FormField>
        <FormField label="Email" name="email">
          <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="email@example.com" />
        </FormField>
        <FormField label="Phone / WhatsApp" name="phone">
          <Input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="9876543210" />
        </FormField>
        <FormField label="Lifecycle stage" name="stage">
          <Select value={stage} onChange={(e) => setStage(e.target.value as LifecycleStage)}>
            {STAGES.map((s) => (
              <option key={s} value={s}>{s.toUpperCase()}</option>
            ))}
          </Select>
        </FormField>
        <div className="flex justify-end gap-2">
          <Btn variant="ghost" className="text-xs" onClick={onClose}>Cancel</Btn>
          <Btn
            variant="primary"
            className="text-xs"
            loading={createMutation.isPending}
            disabled={!name.trim()}
            onClick={() => createMutation.mutate()}
          >
            Create contact
          </Btn>
        </div>
      </div>
    </Modal>
  );
}

export function ImportMapperModal({
  open,
  onClose,
  clientId,
}: {
  open: boolean;
  onClose: () => void;
  clientId: string;
}) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});

  useEffect(() => {
    if (!open) {
      setFile(null);
      setPreview(null);
      setMapping({});
    }
  }, [open]);

  const previewMutation = useMutation({
    mutationFn: async (f: File) => {
      const form = new FormData();
      form.append("file", f);
      const { data } = await api.post<ImportPreview>("/contacts/import/preview", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      return data;
    },
    onSuccess: (data) => {
      setPreview(data);
      const auto: Record<string, string> = {};
      for (const field of CRM_FIELDS) {
        const match = data.headers.find(
          (h) => h.toLowerCase().replace(/\s/g, "") === field.key.toLowerCase()
        );
        if (match) auto[field.key] = match;
      }
      setMapping(auto);
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const importMutation = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error("No file");
      const form = new FormData();
      form.append("file", file);
      form.append("columnMap", JSON.stringify(mapping));
      form.append("dedupeByEmail", "true");
      const { data } = await api.post<ContactImportResult>(
        `/contacts/import/mapped?clientId=${clientId}`,
        form,
        { headers: { "Content-Type": "multipart/form-data" } }
      );
      return data;
    },
    onSuccess: (result) => {
      toast(
        `Imported ${result.imported}, updated ${result.updated ?? 0}, skipped ${result.skipped}`,
        "success"
      );
      queryClient.invalidateQueries({ queryKey: ["contacts"] });
      onClose();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const onFile = (f: File) => {
    setFile(f);
    previewMutation.mutate(f);
  };

  const headerOptions = useMemo(
    () => preview?.headers ?? [],
    [preview?.headers]
  );

  return (
    <Modal open={open} onClose={onClose} title="Import CSV with column mapping">
      <div className="space-y-4 text-sm">
        {!file ? (
          <label className="flex cursor-pointer flex-col items-center gap-2 rounded-card border border-dashed border-border-hairline p-6">
            <span className="text-text-secondary">Drop or choose a CSV file</span>
            <input
              type="file"
              accept=".csv"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) onFile(f);
              }}
            />
            <span className="text-xs text-accent-cyan">Browse files</span>
          </label>
        ) : previewMutation.isPending ? (
          <p className="text-text-muted">Reading columns…</p>
        ) : (
          <>
            <p className="text-text-muted">
              Map CSV columns to contact fields. File: {file.name}
            </p>
            <div className="grid gap-3">
              {CRM_FIELDS.map((field) => (
                <FormField key={field.key} label={field.label} name={field.key}>
                  <Select
                    value={mapping[field.key] ?? ""}
                    onChange={(e) =>
                      setMapping((m) => ({ ...m, [field.key]: e.target.value }))
                    }
                  >
                    <option value="">— skip —</option>
                    {headerOptions.map((h) => (
                      <option key={h} value={h}>
                        {h}
                      </option>
                    ))}
                  </Select>
                </FormField>
              ))}
            </div>
            {preview?.sampleRows[0] && (
              <pre className="max-h-24 overflow-auto rounded-card bg-navy-deep/50 p-2 text-[10px] text-text-muted">
                {JSON.stringify(preview.sampleRows[0], null, 2)}
              </pre>
            )}
            <div className="flex justify-end gap-2">
              <Btn variant="ghost" className="text-xs" onClick={onClose}>
                Cancel
              </Btn>
              <Btn
                variant="primary"
                className="text-xs"
                disabled={!mapping.name || importMutation.isPending}
                onClick={() => importMutation.mutate()}
              >
                {importMutation.isPending ? "Importing…" : "Import"}
              </Btn>
            </div>
          </>
        )}
      </div>
    </Modal>
  );
}

export function DedupModal({
  open,
  onClose,
  clientId,
}: {
  open: boolean;
  onClose: () => void;
  clientId: string;
}) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [primaryByGroup, setPrimaryByGroup] = useState<Record<number, string>>({});

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["contact-duplicates", clientId],
    queryFn: async () => {
      const { data: res } = await api.get<{ groups: DuplicateGroup[]; total: number }>(
        "/contacts/duplicates",
        { params: { clientId } }
      );
      return res;
    },
    enabled: open && !!clientId,
  });

  const mergeMutation = useMutation({
    mutationFn: async ({
      primaryId,
      secondaryIds,
    }: {
      primaryId: string;
      secondaryIds: string[];
    }) => {
      const { data } = await api.post("/contacts/merge", {
        primaryId,
        secondaryIds,
      });
      return data;
    },
    onSuccess: () => {
      toast("Duplicates merged", "success");
      queryClient.invalidateQueries({ queryKey: ["contacts"] });
      refetch();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const groups = data?.groups ?? [];

  return (
    <Modal open={open} onClose={onClose} title="Duplicate contacts">
      <div className="space-y-4 text-sm max-h-[60vh] overflow-y-auto">
        {isLoading ? (
          <p className="text-text-muted">Scanning for duplicates…</p>
        ) : groups.length === 0 ? (
          <p className="text-text-muted">No duplicate groups found.</p>
        ) : (
          groups.map((group, idx) => {
            const primary =
              primaryByGroup[idx] ?? group.contacts[0]?.id ?? "";
            const secondaryIds = group.contacts
              .filter((c) => c.id !== primary)
              .map((c) => c.id);
            return (
              <div
                key={idx}
                className="rounded-card border border-border-hairline p-3 space-y-2"
              >
                <p className="text-[10px] uppercase text-text-muted">
                  Match: {group.matchReason}
                </p>
                {group.contacts.map((c) => (
                  <label key={c.id} className="flex items-center gap-2">
                    <input
                      type="radio"
                      name={`primary-${idx}`}
                      checked={primary === c.id}
                      onChange={() =>
                        setPrimaryByGroup((p) => ({ ...p, [idx]: c.id }))
                      }
                    />
                    <span>
                      {c.name} — {c.email || c.phone} (score {c.score})
                    </span>
                  </label>
                ))}
                <Btn
                  variant="primary"
                  className="text-xs"
                  disabled={!primary || secondaryIds.length === 0 || mergeMutation.isPending}
                  onClick={() =>
                    mergeMutation.mutate({ primaryId: primary, secondaryIds })
                  }
                >
                  Merge into primary
                </Btn>
              </div>
            );
          })
        )}
      </div>
    </Modal>
  );
}

export function FieldBuilderModal({
  open,
  onClose,
  clientId,
}: {
  open: boolean;
  onClose: () => void;
  clientId: string;
}) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [label, setLabel] = useState("");
  const [fieldType, setFieldType] = useState<ContactFieldType>("text");
  const [options, setOptions] = useState("");

  const { data: fields, refetch } = useQuery({
    queryKey: ["contact-fields", clientId],
    queryFn: async () => {
      const { data } = await api.get<ContactFieldDefinition[]>("/contact-fields", {
        params: { clientId },
      });
      return data;
    },
    enabled: open && !!clientId,
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const key = label.trim().toLowerCase().replace(/\s+/g, "_");
      const { data } = await api.post<ContactFieldDefinition>("/contact-fields", {
        clientId,
        key,
        label: label.trim(),
        fieldType,
        options: fieldType === "select" ? options.split(",").map((o) => o.trim()).filter(Boolean) : [],
      });
      return data;
    },
    onSuccess: () => {
      toast("Custom field created", "success");
      setLabel("");
      setOptions("");
      refetch();
      queryClient.invalidateQueries({ queryKey: ["contact-fields", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const deleteMutation = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/contact-fields/${id}`);
    },
    onSuccess: () => {
      toast("Field removed", "success");
      refetch();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  return (
    <Modal open={open} onClose={onClose} title="Custom field builder">
      <div className="space-y-4 text-sm">
        <div className="grid gap-3">
          <FormField label="Label" name="label">
            <Input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="Budget range" />
          </FormField>
          <FormField label="Type" name="type">
            <Select value={fieldType} onChange={(e) => setFieldType(e.target.value as ContactFieldType)}>
              <option value="text">Text</option>
              <option value="number">Number</option>
              <option value="date">Date</option>
              <option value="select">Select</option>
              <option value="boolean">Yes/No</option>
            </Select>
          </FormField>
          {fieldType === "select" && (
            <FormField label="Options (comma-separated)" name="options">
              <Input value={options} onChange={(e) => setOptions(e.target.value)} placeholder="Small, Medium, Enterprise" />
            </FormField>
          )}
          <Btn
            variant="primary"
            className="text-xs w-fit"
            disabled={!label.trim() || createMutation.isPending}
            onClick={() => createMutation.mutate()}
          >
            Add field
          </Btn>
        </div>

        <div>
          <p className="text-[10px] uppercase text-text-muted mb-2">Defined fields</p>
          {(fields ?? []).length === 0 ? (
            <p className="text-text-muted">No custom fields yet.</p>
          ) : (
            <ul className="space-y-1">
              {fields!.map((f) => (
                <li key={f._id} className="flex items-center justify-between gap-2">
                  <span>
                    {f.label} <span className="text-text-muted">({f.fieldType})</span>
                  </span>
                  <Btn
                    variant="ghost"
                    className="text-xs text-status-red"
                    onClick={() => deleteMutation.mutate(f._id)}
                  >
                    Remove
                  </Btn>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </Modal>
  );
}
