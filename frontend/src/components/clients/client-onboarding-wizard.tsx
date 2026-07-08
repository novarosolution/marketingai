"use client";

import { useCallback, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useSubAccount } from "@/contexts/sub-account-context";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { Modal, useConfirm } from "@/components/ui/modal";
import { Btn } from "@/components/ui/btn";
import {
  FormActions,
  FormGrid,
  FormSaveStatus,
  FormSection,
  WizardProgress,
} from "@/components/ui/form-layout";
import {
  ValidatedSelectField,
  ValidatedTextAreaField,
  ValidatedTextField,
} from "@/components/ui/validated-field";
import { useFormDraft } from "@/hooks/use-form-draft";
import { useBlurValidation } from "@/hooks/use-blur-validation";
import { INDUSTRY_SUGGESTIONS } from "@/lib/user-prefs";
import { onboardingClientErrors, portalUserErrors } from "@/lib/validation";

const STEPS = [
  { id: "client", label: "Client" },
  { id: "brand", label: "Brand kit" },
  { id: "portal", label: "Portal user" },
  { id: "channels", label: "Channels" },
] as const;

type StepId = (typeof STEPS)[number]["id"];

type WizardDraft = {
  step: StepId;
  clientId: string;
  name: string;
  industry: string;
  type: "service" | "product";
  email: string;
  phone: string;
  brandNotes: string;
  voice: string;
  accentColor: string;
  portalName: string;
  portalEmail: string;
  portalPassword: string;
};

const INITIAL: WizardDraft = {
  step: "client",
  clientId: "",
  name: "",
  industry: "",
  type: "service",
  email: "",
  phone: "",
  brandNotes: "",
  voice: "Professional yet approachable. Gujarat SMB focus. Use ₹ for pricing.",
  accentColor: "#2A6BFF",
  portalName: "",
  portalEmail: "",
  portalPassword: "",
};

interface Props {
  open: boolean;
  onClose: () => void;
}

export function ClientOnboardingWizard({ open, onClose }: Props) {
  const router = useRouter();
  const { subAccountId } = useSubAccount();
  const { setClientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();

  const { values, setField, update, status, dirty, clearDraft, resetDirty } = useFormDraft<WizardDraft>({
    storageKey: "client_onboarding_wizard",
    initial: INITIAL,
    enabled: open,
  });

  const step = values.step;
  const clientId = values.clientId;

  const clientValidation = useBlurValidation(
    { name: values.name, industry: values.industry, email: values.email, phone: values.phone },
    {
      name: (v) => onboardingClientErrors({ name: v, industry: values.industry, email: values.email, phone: values.phone }).name,
      industry: (v) => onboardingClientErrors({ name: values.name, industry: v, email: values.email, phone: values.phone }).industry,
      email: (v) => onboardingClientErrors({ name: values.name, industry: values.industry, email: v, phone: values.phone }).email,
      phone: (v) => onboardingClientErrors({ name: values.name, industry: values.industry, email: values.email, phone: v }).phone,
    }
  );

  const portalValidation = useBlurValidation(
    {
      portalName: values.portalName,
      portalEmail: values.portalEmail,
      portalPassword: values.portalPassword,
    },
    {
      portalName: (v) => portalUserErrors({ portalName: v, portalEmail: values.portalEmail, portalPassword: values.portalPassword }).portalName,
      portalEmail: (v) => portalUserErrors({ portalName: values.portalName, portalEmail: v, portalPassword: values.portalPassword }).portalEmail,
      portalPassword: (v) => portalUserErrors({ portalName: values.portalName, portalEmail: values.portalEmail, portalPassword: v }).portalPassword,
    }
  );

  useEffect(() => {
    if (open && values.portalEmail && !values.portalName && values.name) {
      setField("portalName", values.name);
    }
  }, [open, values.name, values.portalEmail, values.portalName, setField]);

  const createClient = useMutation({
    mutationFn: async () => {
      const { data } = await api.post("/clients", {
        name: values.name,
        industry: values.industry,
        type: values.type,
        brandNotes: values.brandNotes,
        subAccountId,
        contact: { email: values.email, phone: values.phone, whatsapp: values.phone },
      });
      return data as { _id: string };
    },
    onSuccess: (data) => {
      update({ clientId: data._id, step: "brand" });
      setClientId(data._id);
      queryClient.invalidateQueries({ queryKey: ["clients"] });
      toast("Client created", "success");
      clientValidation.resetTouched();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const saveBrandKit = useMutation({
    mutationFn: async () => {
      await api.put(
        "/brand-kits",
        {
          voice: values.voice,
          colors: [
            { name: "Primary", hex: values.accentColor },
            { name: "Navy", hex: "#0A1628" },
          ],
        },
        { params: { clientId } }
      );
    },
    onSuccess: () => {
      update({ step: "portal" });
      toast("Brand kit saved", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const invitePortal = useMutation({
    mutationFn: async () => {
      await api.post(`/clients/${clientId}/portal-users`, {
        name: values.portalName,
        email: values.portalEmail,
        password: values.portalPassword,
      });
    },
    onSuccess: () => {
      update({ step: "channels" });
      toast("Portal user invited", "success");
      portalValidation.resetTouched();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const handleClose = useCallback(async () => {
    if (dirty) {
      const ok = await confirm({
        title: "Close onboarding?",
        message:
          "Your progress is saved as a draft — you can resume later from Clients → Onboard.",
        confirmLabel: "Close",
      });
      if (!ok) return;
    }
    onClose();
  }, [confirm, dirty, onClose]);

  const finish = () => {
    clearDraft();
    resetDirty();
    setClientId(clientId);
    onClose();
    router.push("/settings?tab=integrations");
  };

  const goBack = () => {
    const idx = STEPS.findIndex((s) => s.id === step);
    if (idx > 0) update({ step: STEPS[idx - 1].id });
  };

  const stepIndex = STEPS.findIndex((s) => s.id === step);

  return (
    <Modal open={open} onClose={handleClose} title="Onboard new client" size="lg">
      <div className="space-y-5">
        <WizardProgress steps={STEPS} currentId={step} />
        <FormSaveStatus status={status} />

        {step === "client" && (
          <>
            <FormSection
              title="Client basics"
              description="We'll use this across dashboards, AI context, and reports."
            >
              <FormGrid cols={2}>
                <ValidatedTextField
                  label="Client name"
                  name="clientName"
                  required
                  value={values.name}
                  onChange={(v) => setField("name", v)}
                  onBlur={() => clientValidation.touch("name")}
                  error={clientValidation.fieldError("name")}
                  placeholder="Acme Wellness"
                  autoComplete="organization"
                />
                <ValidatedTextField
                  label="Industry"
                  name="industry"
                  required
                  value={values.industry}
                  onChange={(v) => setField("industry", v)}
                  onBlur={() => clientValidation.touch("industry")}
                  error={clientValidation.fieldError("industry")}
                  placeholder="Healthcare"
                  list="industry-suggestions"
                />
                <ValidatedSelectField
                  label="Business type"
                  name="type"
                  value={values.type}
                  onChange={(v) => setField("type", v as "service" | "product")}
                >
                  <option value="service">Service</option>
                  <option value="product">Product</option>
                </ValidatedSelectField>
                <ValidatedTextField
                  label="Contact email"
                  name="email"
                  type="email"
                  required
                  value={values.email}
                  onChange={(v) => setField("email", v)}
                  onBlur={() => clientValidation.touch("email")}
                  error={clientValidation.fieldError("email")}
                  autoComplete="email"
                  inputMode="email"
                />
                <ValidatedTextField
                  label="Phone / WhatsApp"
                  name="phone"
                  type="tel"
                  value={values.phone}
                  onChange={(v) => setField("phone", v)}
                  onBlur={() => clientValidation.touch("phone")}
                  error={clientValidation.fieldError("phone")}
                  placeholder="+91 …"
                  autoComplete="tel"
                  inputMode="tel"
                />
              </FormGrid>
              <ValidatedTextAreaField
                label="Brand notes"
                name="brandNotes"
                value={values.brandNotes}
                onChange={(v) => setField("brandNotes", v)}
                placeholder="Tone, audience, competitors — anything AI should know"
                rows={3}
              />
              <datalist id="industry-suggestions">
                {INDUSTRY_SUGGESTIONS.map((i) => (
                  <option key={i} value={i} />
                ))}
              </datalist>
            </FormSection>
            <FormActions>
              <Btn variant="ghost" onClick={handleClose}>
                Cancel
              </Btn>
              <Btn
                disabled={!subAccountId || createClient.isPending}
                loading={createClient.isPending}
                onClick={() => {
                  clientValidation.touchAll();
                  if (Object.keys(onboardingClientErrors(values)).length) return;
                  createClient.mutate();
                }}
              >
                Create & continue
              </Btn>
            </FormActions>
          </>
        )}

        {step === "brand" && (
          <>
            <FormSection title="Brand kit" description="Optional — skip if you'll add this later.">
              <ValidatedTextAreaField
                label="Brand voice"
                name="brandVoice"
                value={values.voice}
                onChange={(v) => setField("voice", v)}
                rows={4}
              />
              <ValidatedTextField
                label="Accent color"
                name="accentColor"
                type="color"
                value={values.accentColor}
                onChange={(v) => setField("accentColor", v)}
              />
            </FormSection>
            <FormActions>
              <Btn variant="ghost" onClick={goBack}>
                Back
              </Btn>
              <Btn variant="ghost" onClick={() => update({ step: "portal" })}>
                Skip
              </Btn>
              <Btn disabled={saveBrandKit.isPending} loading={saveBrandKit.isPending} onClick={() => saveBrandKit.mutate()}>
                Save & continue
              </Btn>
            </FormActions>
          </>
        )}

        {step === "portal" && (
          <>
            <FormSection
              title="Portal user"
              description="Give your client a login for reports, invoices, and approvals."
            >
              <FormGrid cols={1}>
                <ValidatedTextField
                  label="Portal user name"
                  name="portalName"
                  required
                  value={values.portalName}
                  onChange={(v) => setField("portalName", v)}
                  onBlur={() => portalValidation.touch("portalName")}
                  error={portalValidation.fieldError("portalName")}
                  autoComplete="name"
                />
                <ValidatedTextField
                  label="Portal email"
                  name="portalEmail"
                  type="email"
                  required
                  value={values.portalEmail}
                  onChange={(v) => setField("portalEmail", v)}
                  onBlur={() => portalValidation.touch("portalEmail")}
                  error={portalValidation.fieldError("portalEmail")}
                  placeholder={values.email || "client@company.com"}
                  autoComplete="email"
                  inputMode="email"
                />
                <ValidatedTextField
                  label="Temporary password"
                  name="portalPassword"
                  type="password"
                  required
                  value={values.portalPassword}
                  onChange={(v) => setField("portalPassword", v)}
                  onBlur={() => portalValidation.touch("portalPassword")}
                  error={portalValidation.fieldError("portalPassword")}
                  hint="Minimum 8 characters"
                  autoComplete="new-password"
                />
              </FormGrid>
            </FormSection>
            <FormActions>
              <Btn variant="ghost" onClick={goBack}>
                Back
              </Btn>
              <Btn variant="ghost" onClick={() => update({ step: "channels" })}>
                Skip
              </Btn>
              <Btn
                disabled={invitePortal.isPending}
                loading={invitePortal.isPending}
                onClick={() => {
                  portalValidation.touchAll();
                  if (Object.keys(portalUserErrors(values)).length) return;
                  invitePortal.mutate();
                }}
              >
                Invite & continue
              </Btn>
            </FormActions>
          </>
        )}

        {step === "channels" && (
          <>
            <FormSection title="You're almost done">
              <p className="type-body text-text-secondary">
                Client <strong className="text-text-primary">{values.name}</strong> is ready.
                Connect Meta, Google, WhatsApp, email, and payments from the integrations hub.
              </p>
            </FormSection>
            <FormActions>
              {stepIndex > 0 && (
                <Btn variant="ghost" onClick={goBack}>
                  Back
                </Btn>
              )}
              <Btn onClick={finish}>Open integrations</Btn>
            </FormActions>
          </>
        )}
      </div>
    </Modal>
  );
}
