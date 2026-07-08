"use client";

import { useCallback, useEffect } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { Contact, LifecycleStage } from "@/lib/types";
import { Modal, useConfirm } from "@/components/ui/modal";
import { Btn } from "@/components/ui/btn";
import { FormActions, FormGrid, FormSaveStatus, FormSection } from "@/components/ui/form-layout";
import { ValidatedSelectField, ValidatedTextField } from "@/components/ui/validated-field";
import { useFormDraft } from "@/hooks/use-form-draft";
import { useBlurValidation } from "@/hooks/use-blur-validation";
import { getPref, setPref, PREF_KEYS, CONTACT_SOURCE_SUGGESTIONS } from "@/lib/user-prefs";
import { contactFormErrors, email, phone, required } from "@/lib/validation";

const STAGES: LifecycleStage[] = ["lead", "mql", "sql", "customer", "lost"];

type ContactDraft = {
  name: string;
  email: string;
  phone: string;
  stage: LifecycleStage;
  source: string;
};

const INITIAL: ContactDraft = {
  name: "",
  email: "",
  phone: "",
  stage: "lead",
  source: "",
};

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
  const confirm = useConfirm();

  const { values, setField, update, status, dirty, clearDraft, resetDirty } = useFormDraft<ContactDraft>({
    storageKey: `contact_create_${clientId}`,
    initial: {
      ...INITIAL,
      stage: getPref(PREF_KEYS.contactStage, "lead" as LifecycleStage),
      source: getPref(PREF_KEYS.contactSource, ""),
    },
    enabled: open,
  });

  const { fieldError, touch, touchAll, resetTouched } = useBlurValidation(values, {
    name: (v) => required(v, "Name"),
    email: (v, all) => {
      const err = email(v);
      if (err) return err;
      if (!v.trim() && !all.phone.trim()) {
        return "Add an email or phone so you can reach this contact";
      }
      return undefined;
    },
    phone: (v) => phone(v),
  });

  useEffect(() => {
    if (open) {
      update({
        stage: getPref(PREF_KEYS.contactStage, "lead" as LifecycleStage),
        source: getPref(PREF_KEYS.contactSource, values.source),
      });
      resetTouched();
    }
  }, [open]); // eslint-disable-line react-hooks/exhaustive-deps

  const createMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<Contact>("/contacts", {
        clientId,
        name: values.name.trim(),
        email: values.email.trim(),
        phone: values.phone.trim(),
        whatsapp: values.phone.trim(),
        lifecycleStage: values.stage,
        source: values.source.trim() || "manual",
      });
      return data;
    },
    onSuccess: () => {
      setPref(PREF_KEYS.contactStage, values.stage);
      if (values.source.trim()) setPref(PREF_KEYS.contactSource, values.source.trim());
      clearDraft();
      resetDirty();
      toast("Contact created", "success");
      queryClient.invalidateQueries({ queryKey: ["contacts"] });
      onClose();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const handleClose = useCallback(async () => {
    if (dirty && (values.name || values.email || values.phone)) {
      const ok = await confirm({
        title: "Discard draft?",
        message: "You have unsaved contact details. Your draft is saved locally — discard anyway?",
        confirmLabel: "Discard",
        variant: "danger",
      });
      if (!ok) return;
    }
    resetTouched();
    onClose();
  }, [confirm, dirty, onClose, resetTouched, values.email, values.name, values.phone]);

  const submit = () => {
    touchAll();
    if (Object.keys(contactFormErrors(values)).length) return;
    createMutation.mutate();
  };

  return (
    <Modal open={open} onClose={handleClose} title="Add contact" size="md">
      <div className="space-y-5">
        <FormSaveStatus status={status} />

        <FormSection
          title="Contact details"
          description="Name first — email or phone is enough to reach them."
        >
          <FormGrid cols={1}>
            <ValidatedTextField
              label="Full name"
              name="name"
              required
              value={values.name}
              onChange={(v) => setField("name", v)}
              onBlur={() => touch("name")}
              error={fieldError("name")}
              placeholder="e.g. Priya Sharma"
              autoComplete="name"
              autoFocus
            />
            <FormGrid cols={2}>
              <ValidatedTextField
                label="Email"
                name="email"
                type="email"
                value={values.email}
                onChange={(v) => setField("email", v)}
                onBlur={() => touch("email")}
                error={fieldError("email")}
                placeholder="name@company.com"
                autoComplete="email"
                inputMode="email"
                hint="Optional if phone is provided"
              />
              <ValidatedTextField
                label="Phone / WhatsApp"
                name="phone"
                type="tel"
                value={values.phone}
                onChange={(v) => setField("phone", v)}
                onBlur={() => touch("phone")}
                error={fieldError("phone")}
                placeholder="9876543210"
                autoComplete="tel"
                inputMode="tel"
              />
            </FormGrid>
          </FormGrid>
        </FormSection>

        <FormSection title="Classification">
          <FormGrid cols={2}>
            <ValidatedSelectField
              label="Lifecycle stage"
              name="stage"
              value={values.stage}
              onChange={(v) => setField("stage", v as LifecycleStage)}
              hint="Remembers your last choice"
            >
              {STAGES.map((s) => (
                <option key={s} value={s}>
                  {s.toUpperCase()}
                </option>
              ))}
            </ValidatedSelectField>
            <ValidatedTextField
              label="Source"
              name="source"
              value={values.source}
              onChange={(v) => setField("source", v)}
              placeholder="Referral, website, ads…"
              list="contact-source-suggestions"
              hint="Optional — helps attribution"
            />
          </FormGrid>
          <datalist id="contact-source-suggestions">
            {CONTACT_SOURCE_SUGGESTIONS.map((s) => (
              <option key={s} value={s} />
            ))}
          </datalist>
        </FormSection>

        <FormActions>
          <Btn variant="ghost" onClick={handleClose}>
            Cancel
          </Btn>
          <Btn loading={createMutation.isPending} onClick={submit}>
            Create contact
          </Btn>
        </FormActions>
      </div>
    </Modal>
  );
}
