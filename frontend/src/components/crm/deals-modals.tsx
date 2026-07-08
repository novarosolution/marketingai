"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { Deal, Pipeline } from "@/lib/types";
import { Modal } from "@/components/ui/modal";
import { Btn } from "@/components/ui/btn";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { getPref, setPref, PREF_KEYS } from "@/lib/user-prefs";
import { dealFormErrors } from "@/lib/validation";

export { DealDrawer } from "@/components/records/deal-drawer";

export function CreateDealModal({
  open,
  onClose,
  clientId,
  pipeline,
}: {
  open: boolean;
  onClose: () => void;
  clientId: string;
  pipeline: Pipeline;
}) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const defaultStage =
    getPref(PREF_KEYS.dealStage, pipeline.stages[0] ?? "") ||
    pipeline.stages[0] ||
    "";

  const [title, setTitle] = useState("");
  const [value, setValue] = useState("");
  const [stage, setStage] = useState(defaultStage);
  const [touched, setTouched] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (open) {
      setStage(getPref(PREF_KEYS.dealStage, pipeline.stages[0] ?? ""));
      setTouched({});
    } else {
      setTitle("");
      setValue("");
    }
  }, [open, pipeline.stages]);

  const errors = useMemo(() => dealFormErrors({ title, value }), [title, value]);
  const showError = (field: keyof typeof errors) =>
    touched[field] ? errors[field] : undefined;

  const create = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<Deal>("/deals", {
        clientId,
        pipelineId: pipeline._id,
        title: title.trim(),
        value: Number(value) || 0,
        stage,
        currency: "INR",
      });
      return data;
    },
    onSuccess: () => {
      setPref(PREF_KEYS.dealStage, stage);
      toast("Deal created", "success");
      queryClient.invalidateQueries({ queryKey: ["deals"] });
      queryClient.invalidateQueries({ queryKey: ["deals-stats"] });
      onClose();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const submit = () => {
    setTouched({ title: true, value: true });
    if (Object.keys(dealFormErrors({ title, value })).length) return;
    create.mutate();
  };

  return (
    <Modal open={open} onClose={onClose} title="New deal" size="md">
      <div className="space-y-3">
        <FormField label="Title" name="title" required error={showError("title")} hint="What are you selling?">
          <Input
            id="title"
            name="title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            onBlur={() => setTouched((t) => ({ ...t, title: true }))}
            autoFocus
            aria-invalid={!!showError("title")}
          />
        </FormField>
        <FormField label="Value (₹)" name="value" error={showError("value")} hint="Leave blank for TBD">
          <Input
            id="value"
            name="value"
            type="number"
            min={0}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onBlur={() => setTouched((t) => ({ ...t, value: true }))}
            aria-invalid={!!showError("value")}
          />
        </FormField>
        <FormField label="Stage" name="stage" hint="Remembers your last pipeline stage">
          <select
            id="stage"
            name="stage"
            value={stage}
            onChange={(e) => setStage(e.target.value)}
            className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
          >
            {pipeline.stages.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </FormField>
        <div className="flex justify-end gap-2 pt-1">
          <Btn variant="ghost" className="text-xs" onClick={onClose}>
            Cancel
          </Btn>
          <Btn variant="primary" loading={create.isPending} onClick={submit}>
            Create deal
          </Btn>
        </div>
      </div>
    </Modal>
  );
}

export function LostReasonModal({
  open,
  deal,
  onClose,
  onSaved,
}: {
  open: boolean;
  deal: Deal | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { toast } = useToast();
  const [reason, setReason] = useState("price");
  const [notes, setNotes] = useState("");

  const save = useMutation({
    mutationFn: async () => {
      if (!deal) return;
      const lostReason = notes.trim() ? `${reason}: ${notes.trim()}` : reason;
      await api.patch(`/deals/${deal._id}`, { status: "lost", lostReason });
    },
    onSuccess: () => {
      toast("Deal marked lost", "success");
      onSaved();
      onClose();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (!deal) return null;

  return (
    <Modal open={open} onClose={onClose} title="Mark deal lost" size="sm">
      <p className="mb-3 text-sm text-text-muted">{deal.title}</p>
      <FormField label="Reason" name="lostReason" required>
        <select
          id="lostReason"
          name="lostReason"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
        >
          {(
            [
              ["price", "Price / budget"],
              ["competitor", "Chose competitor"],
              ["timing", "Bad timing"],
              ["no_budget", "No budget"],
              ["no_response", "No response"],
              ["scope_mismatch", "Scope mismatch"],
              ["other", "Other"],
            ] as const
          ).map(([v, label]) => (
            <option key={v} value={v}>
              {label}
            </option>
          ))}
        </select>
      </FormField>
      <FormField label="Notes (optional)" name="lostNotes">
        <textarea
          id="lostNotes"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          rows={2}
          className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
        />
      </FormField>
      <Btn variant="danger" disabled={save.isPending} onClick={() => save.mutate()}>
        Confirm lost
      </Btn>
    </Modal>
  );
}
