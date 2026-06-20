"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useSubAccount } from "@/contexts/sub-account-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { usePermissions } from "@/hooks/use-permissions";
import type {
  BrandProfile,
  Offering,
  Persona,
  SetupWizardInProgressItem,
  SetupWizardRead,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

const STEPS = [
  { id: "basics", label: "Basics" },
  { id: "about", label: "About" },
  { id: "offerings", label: "Offerings" },
  { id: "audience", label: "Audience" },
  { id: "voice", label: "Voice" },
  { id: "visuals", label: "Visuals" },
  { id: "goals", label: "Goals" },
  { id: "connect", label: "Connect" },
  { id: "portal", label: "Portal" },
  { id: "review", label: "Review" },
] as const;

type StepId = (typeof STEPS)[number]["id"];

const LANGUAGE_OPTIONS = ["English", "Hindi", "Gujarati", "Marathi", "Tamil", "Telugu"];

function ProgressBar({ current }: { current: StepId }) {
  const idx = STEPS.findIndex((s) => s.id === current);
  return (
    <div className="mb-6" data-testid="wizard-progress">
      <div className="flex justify-between text-[10px] text-text-muted mb-2">
        <span>Step {idx + 1} of {STEPS.length}</span>
        <span>{Math.round(((idx + 1) / STEPS.length) * 100)}%</span>
      </div>
      <div className="h-1.5 rounded-full bg-navy-deep/80 overflow-hidden">
        <div
          className="h-full bg-accent-royal transition-all duration-300"
          style={{ width: `${((idx + 1) / STEPS.length) * 100}%` }}
        />
      </div>
      <div className="mt-3 flex flex-wrap gap-1.5">
        {STEPS.map((s, i) => (
          <span
            key={s.id}
            className={cn(
              "rounded-full px-2 py-0.5 text-[10px]",
              i <= idx
                ? "bg-accent-royal/20 text-accent-cyan"
                : "bg-navy-deep/60 text-text-muted"
            )}
          >
            {s.label}
          </span>
        ))}
      </div>
    </div>
  );
}

function SuggestionBanner({
  visible,
  onApply,
  onDismiss,
}: {
  visible: boolean;
  onApply: () => void;
  onDismiss: () => void;
}) {
  if (!visible) return null;
  return (
    <div
      className="mb-4 rounded-card border border-accent-cyan/30 bg-accent-cyan/5 p-3 text-sm"
      data-testid="ai-suggestion-banner"
    >
      <p className="font-medium text-accent-cyan">AI suggestions ready</p>
      <p className="mt-1 text-xs text-text-muted">
        Review and edit below, then Save &amp; continue. Nothing is saved until you confirm.
      </p>
      <div className="mt-2 flex gap-2">
        <Btn variant="ghost" className="text-xs" onClick={onApply}>
          Apply suggestions to form
        </Btn>
        <Btn variant="ghost" className="text-xs" onClick={onDismiss}>
          Dismiss
        </Btn>
      </div>
    </div>
  );
}

export function ClientSetupWizardPage({ clientId }: { clientId?: string }) {
  const router = useRouter();
  const { subAccountId } = useSubAccount();
  const { canManage } = usePermissions();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [step, setStep] = useState<StepId>("basics");
  const [localClientId, setLocalClientId] = useState(clientId ?? "");
  const [suggestion, setSuggestion] = useState<Record<string, unknown> | null>(null);
  const [showSuggestion, setShowSuggestion] = useState(false);

  // Basics
  const [name, setName] = useState("");
  const [industry, setIndustry] = useState("");
  const [type, setType] = useState<"service" | "product">("service");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [brandName, setBrandName] = useState("");
  const [city, setCity] = useState("");
  const [website, setWebsite] = useState("");
  const [languages, setLanguages] = useState<string[]>(["English", "Hindi"]);

  // About
  const [oneLiner, setOneLiner] = useState("");
  const [description, setDescription] = useState("");
  const [mission, setMission] = useState("");
  const [websiteDraftUrl, setWebsiteDraftUrl] = useState("");

  // Offerings / audience / voice / goals
  const [offerings, setOfferings] = useState<Offering[]>([]);
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [usps, setUsps] = useState<string[]>([]);
  const [competitors, setCompetitors] = useState<string[]>([]);
  const [differentiator, setDifferentiator] = useState("");
  const [tone, setTone] = useState("");
  const [doSay, setDoSay] = useState("");
  const [dontSay, setDontSay] = useState("");
  const [goals, setGoals] = useState("");
  const [monthlyBudget, setMonthlyBudget] = useState("");
  const [channels, setChannels] = useState<string[]>([]);

  // Visuals
  const [logoAssetId, setLogoAssetId] = useState("");
  const [colors, setColors] = useState<{ name: string; hex: string }[]>([
    { name: "Primary", hex: "#2A6BFF" },
  ]);
  const [uploading, setUploading] = useState(false);

  // Portal
  const [portalName, setPortalName] = useState("");
  const [portalEmail, setPortalEmail] = useState("");
  const [portalPassword, setPortalPassword] = useState("");
  const [portalRole, setPortalRole] = useState<"viewer" | "approver">("approver");
  const [portalSkipped, setPortalSkipped] = useState(false);
  const [connectSkipped, setConnectSkipped] = useState(false);

  const activeId = localClientId || clientId;

  const { data: inProgress, isLoading: loadingResume } = useQuery({
    queryKey: ["setup-wizard-in-progress", subAccountId],
    queryFn: async () => {
      const { data } = await api.get<SetupWizardInProgressItem[]>(
        "/clients/setup-wizard/in-progress",
        { params: { subAccountId } }
      );
      return data;
    },
    enabled: !activeId && !!subAccountId,
  });

  const { data: wizardState, isLoading: loadingState } = useQuery({
    queryKey: ["setup-wizard", activeId],
    queryFn: async () => {
      const { data } = await api.get<SetupWizardRead>(`/clients/setup-wizard/${activeId}`);
      return data;
    },
    enabled: !!activeId,
  });

  const hydrateFromState = useCallback((state: SetupWizardRead) => {
    const b = state.basics;
    if (b) {
      setName(b.name);
      setIndustry(b.industry);
      setType(b.type);
      setEmail(b.contact.email);
      setPhone(b.contact.phone || b.contact.whatsapp || "");
      setBrandName(b.brandName || b.name);
      setCity(b.city);
      setWebsite(b.website);
      setLanguages(b.languages?.length ? b.languages : ["English", "Hindi"]);
    }
    const p = state.brandProfile as BrandProfile;
    if (p) {
      setOneLiner(p.oneLiner || "");
      setDescription(p.description || "");
      setMission(p.mission || "");
      setWebsiteDraftUrl(p.website || "");
      setOfferings(p.offerings || []);
      setPersonas(p.personas || []);
      setUsps(p.usps || []);
      setCompetitors(p.competitors || []);
      setDifferentiator(p.differentiator || "");
      setTone(p.voice?.tone || "");
      setDoSay((p.voice?.doSay || []).join(", "));
      setDontSay((p.voice?.dontSay || []).join(", "));
      setGoals((p.goals?.goals || []).join("\n"));
      setMonthlyBudget(p.goals?.monthlyBudgetInr?.toString() || "");
      setChannels(p.goals?.priorityChannels || []);
      setLogoAssetId(p.primaryLogoAssetId || "");
    }
    setStep(state.setupWizard.currentStep as StepId);
    setConnectSkipped(state.setupWizard.connectSkipped);
    setPortalSkipped(state.setupWizard.portalSkipped);
  }, []);

  useEffect(() => {
    if (wizardState) hydrateFromState(wizardState);
  }, [wizardState, hydrateFromState]);

  const createClient = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<SetupWizardRead>("/clients/setup-wizard", {
        subAccountId,
        basics: {
          name,
          industry,
          type,
          contact: { email, phone, whatsapp: phone },
          brandName: brandName || name,
          city,
          website,
          languages,
        },
      });
      return data;
    },
    onSuccess: (data) => {
      setLocalClientId(data.clientId);
      toast("Client draft saved — continue setup", "success");
      router.push(`/clients/setup/${data.clientId}`);
      queryClient.invalidateQueries({ queryKey: ["clients"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const saveStep = useMutation({
    mutationFn: async (payload: Record<string, unknown>) => {
      const { data } = await api.put<SetupWizardRead>(
        `/clients/setup-wizard/${activeId}/step`,
        payload
      );
      return data;
    },
    onSuccess: (data) => {
      hydrateFromState(data);
      toast("Progress saved", "success");
      queryClient.invalidateQueries({ queryKey: ["setup-wizard", activeId] });
      queryClient.invalidateQueries({ queryKey: ["setup-wizard-in-progress"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const finishWizard = useMutation({
    mutationFn: async () => {
      const { data } = await api.post(`/clients/setup-wizard/${activeId}/finish`);
      return data;
    },
    onSuccess: (data) => {
      toast(
        `Setup complete — ${data.contentItemsSeeded} calendar items + briefing seeded`,
        "success"
      );
      queryClient.invalidateQueries({ queryKey: ["clients"] });
      router.push("/clients");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const suggestWebsite = useMutation({
    mutationFn: async (url: string) => {
      const { data } = await api.post(`/clients/setup-wizard/${activeId}/suggest/website`, {
        websiteUrl: url,
      });
      return data;
    },
    onSuccess: (data) => {
      setSuggestion(data as Record<string, unknown>);
      setShowSuggestion(true);
      toast("AI draft ready — review before applying", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const applyWebsiteSuggestion = () => {
    if (!suggestion) return;
    setOneLiner(String(suggestion.oneLiner || ""));
    setDescription(String(suggestion.description || ""));
    setMission(String(suggestion.mission || ""));
    if (Array.isArray(suggestion.offerings)) setOfferings(suggestion.offerings as Offering[]);
    if (Array.isArray(suggestion.personas)) setPersonas(suggestion.personas as Persona[]);
    if (Array.isArray(suggestion.usps)) setUsps(suggestion.usps as string[]);
    if (Array.isArray(suggestion.competitors)) setCompetitors((suggestion.competitors as string[]).slice(0, 3));
    setDifferentiator(String(suggestion.differentiator || ""));
    const v = suggestion.voice as { tone?: string; doSay?: string[]; dontSay?: string[] } | undefined;
    if (v) {
      setTone(v.tone || "");
      setDoSay((v.doSay || []).join(", "));
      setDontSay((v.dontSay || []).join(", "));
    }
    const g = suggestion.goals as { goals?: string[]; monthlyBudgetInr?: number; priorityChannels?: string[] } | undefined;
    if (g) {
      setGoals((g.goals || []).join("\n"));
      if (g.monthlyBudgetInr) setMonthlyBudget(String(g.monthlyBudgetInr));
      if (g.priorityChannels) setChannels(g.priorityChannels);
    }
    setShowSuggestion(false);
  };

  const suggestOfferings = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ offerings: Offering[] }>(
        `/clients/setup-wizard/${activeId}/suggest/offerings`
      );
      return data.offerings;
    },
    onSuccess: (items) => {
      setOfferings(items);
      toast("AI offering suggestions applied — edit before saving", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const suggestAudience = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{
        personas: Persona[];
        usps: string[];
        competitors: string[];
        differentiator: string;
      }>(`/clients/setup-wizard/${activeId}/suggest/audience`);
      return data;
    },
    onSuccess: (data) => {
      setPersonas(data.personas || []);
      setUsps(data.usps || []);
      setCompetitors((data.competitors || []).slice(0, 3));
      setDifferentiator(data.differentiator || "");
      toast("AI audience suggestions applied — edit before saving", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const suggestVoice = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ tone: string; doSay: string[]; dontSay: string[] }>(
        `/clients/setup-wizard/${activeId}/suggest/voice`
      );
      return data;
    },
    onSuccess: (data) => {
      setTone(data.tone || "");
      setDoSay((data.doSay || []).join(", "));
      setDontSay((data.dontSay || []).join(", "));
      toast("AI voice suggestions applied — edit before saving", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const uploadAsset = async (file: File, folder: string) => {
    if (!activeId) return;
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("clientId", activeId);
      form.append("folder", folder);
      form.append("name", file.name);
      const { data } = await api.post<{ _id: string; url: string }>("/assets/upload", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      if (folder === "brand") {
        setLogoAssetId(data._id);
        const pal = await api.post<{ colors: { name: string; hex: string }[] }>(
          `/clients/setup-wizard/${activeId}/extract-palette`,
          { assetId: data._id }
        );
        if (pal.data.colors?.length) setColors(pal.data.colors);
      }
      await api.post(`/assets/${data._id}/analyze`);
      toast(`${file.name} uploaded & analyzed`, "success");
    } catch (e) {
      toast(getErrorMessage(e), "error");
    } finally {
      setUploading(false);
    }
  };

  const brandProfilePayload = useMemo(
    () => ({
      brandName: brandName || name,
      city,
      website,
      languages,
      oneLiner,
      description,
      mission,
      offerings,
      personas,
      usps,
      competitors: competitors.slice(0, 3),
      differentiator,
      voice: {
        tone,
        doSay: doSay.split(",").map((s) => s.trim()).filter(Boolean),
        dontSay: dontSay.split(",").map((s) => s.trim()).filter(Boolean),
      },
      goals: {
        goals: goals.split("\n").map((s) => s.trim()).filter(Boolean),
        monthlyBudgetInr: monthlyBudget ? Number(monthlyBudget) : undefined,
        priorityChannels: channels,
      },
      primaryLogoAssetId: logoAssetId || undefined,
    }),
    [
      brandName, name, city, website, languages, oneLiner, description, mission,
      offerings, personas, usps, competitors, differentiator, tone, doSay, dontSay,
      goals, monthlyBudget, channels, logoAssetId,
    ]
  );

  const goBack = () => {
    const idx = STEPS.findIndex((s) => s.id === step);
    if (idx > 0) setStep(STEPS[idx - 1].id);
  };

  const handleSaveContinue = async () => {
    if (step === "basics") {
      if (!activeId) {
        if (!name || !industry || !email || !subAccountId) {
          toast("Fill required basics fields", "error");
          return;
        }
        createClient.mutate();
        return;
      }
      await saveStep.mutateAsync({
        step: "basics",
        basics: {
          name, industry, type,
          contact: { email, phone, whatsapp: phone },
          brandName: brandName || name, city, website, languages,
        },
      });
      setStep("about");
      return;
    }
    if (step === "about") {
      await saveStep.mutateAsync({ step: "about", brandProfile: brandProfilePayload });
      setStep("offerings");
      return;
    }
    if (step === "offerings") {
      await saveStep.mutateAsync({ step: "offerings", brandProfile: { offerings } });
      setStep("audience");
      return;
    }
    if (step === "audience") {
      await saveStep.mutateAsync({
        step: "audience",
        brandProfile: { personas, usps, competitors: competitors.slice(0, 3), differentiator },
      });
      setStep("voice");
      return;
    }
    if (step === "voice") {
      await saveStep.mutateAsync({
        step: "voice",
        brandProfile: {
          voice: {
            tone,
            doSay: doSay.split(",").map((s) => s.trim()).filter(Boolean),
            dontSay: dontSay.split(",").map((s) => s.trim()).filter(Boolean),
          },
        },
      });
      setStep("visuals");
      return;
    }
    if (step === "visuals") {
      await saveStep.mutateAsync({
        step: "visuals",
        brandProfile: { primaryLogoAssetId: logoAssetId || undefined },
      });
      await api.put("/brand-kits", { colors, voice: tone || description }, { params: { clientId: activeId } });
      setStep("goals");
      return;
    }
    if (step === "goals") {
      await saveStep.mutateAsync({
        step: "goals",
        brandProfile: {
          goals: {
            goals: goals.split("\n").map((s) => s.trim()).filter(Boolean),
            monthlyBudgetInr: monthlyBudget ? Number(monthlyBudget) : undefined,
            priorityChannels: channels,
          },
        },
      });
      setStep("connect");
      return;
    }
    if (step === "connect") {
      await saveStep.mutateAsync({ step: "connect", connectSkipped });
      setStep("portal");
      return;
    }
    if (step === "portal") {
      if (!portalSkipped && portalName && portalEmail && portalPassword.length >= 8) {
        await saveStep.mutateAsync({
          step: "portal",
          portalSkipped: false,
          portalUser: { name: portalName, email: portalEmail, password: portalPassword, role: portalRole },
        });
      } else {
        await saveStep.mutateAsync({ step: "portal", portalSkipped: true });
      }
      setStep("review");
      return;
    }
    if (step === "review") {
      finishWizard.mutate();
    }
  };

  if (!canManage) {
    return (
      <EmptyState title="Manager access required" description="Only managers can run client setup." />
    );
  }

  if (!activeId && !subAccountId) {
    return (
      <EmptyState
        title="Select a sub-account"
        description="Choose an agency sub-account in the top bar before onboarding a client."
      />
    );
  }

  if (!activeId) {
    return (
      <div className="mx-auto max-w-2xl space-y-6" data-testid="clients-setup-page">
        <Panel title="Client setup wizard" subtitle="Guided onboarding in ~10 minutes">
          {loadingResume ? (
            <PanelSkeleton rows={3} />
          ) : (
            <>
              {inProgress && inProgress.length > 0 && (
                <div className="mb-6">
                  <p className="text-sm font-medium mb-2">Resume in progress</p>
                  <ul className="space-y-2">
                    {inProgress.map((item) => (
                      <li key={item.clientId}>
                        <button
                          type="button"
                          className="w-full rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 text-left text-sm hover:border-accent-royal/40"
                          onClick={() => router.push(`/clients/setup/${item.clientId}`)}
                        >
                          <span className="font-medium">{item.name}</span>
                          <span className="ml-2 text-xs text-text-muted">
                            Step: {item.currentStep}
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <Btn onClick={() => setStep("basics")} data-testid="start-new-setup">
                Start new client setup
              </Btn>
            </>
          )}
        </Panel>
        {step === "basics" && (
          <Panel className="p-4 space-y-3" data-testid="wizard-step-basics">
            <ProgressBar current="basics" />
            <FormField label="Client name" name="name" required>
              <Input value={name} onChange={(e) => setName(e.target.value)} data-testid="wizard-name" />
            </FormField>
            <FormField label="Industry" name="industry" required>
              <Input value={industry} onChange={(e) => setIndustry(e.target.value)} data-testid="wizard-industry" />
            </FormField>
            <FormField label="Brand name" name="brandName">
              <Input value={brandName} onChange={(e) => setBrandName(e.target.value)} placeholder="Public-facing name" />
            </FormField>
            <FormField label="City" name="city">
              <Input value={city} onChange={(e) => setCity(e.target.value)} placeholder="Ahmedabad" />
            </FormField>
            <FormField label="Website" name="website">
              <Input value={website} onChange={(e) => setWebsite(e.target.value)} placeholder="https://" />
            </FormField>
            <FormField label="Contact email" name="email" required>
              <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} data-testid="wizard-email" />
            </FormField>
            <FormField label="Phone / WhatsApp" name="phone">
              <Input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+91 …" />
            </FormField>
            <FormField label="Languages" name="languages">
              <div className="flex flex-wrap gap-2">
                {LANGUAGE_OPTIONS.map((lang) => (
                  <label key={lang} className="flex items-center gap-1 text-xs">
                    <input
                      type="checkbox"
                      checked={languages.includes(lang)}
                      onChange={(e) =>
                        setLanguages((prev) =>
                          e.target.checked ? [...prev, lang] : prev.filter((l) => l !== lang)
                        )
                      }
                    />
                    {lang}
                  </label>
                ))}
              </div>
            </FormField>
            <div className="flex gap-2 pt-2">
              <Btn
                onClick={() => handleSaveContinue()}
                disabled={createClient.isPending}
                data-testid="wizard-save-continue"
              >
                Save &amp; continue
              </Btn>
            </div>
          </Panel>
        )}
      </div>
    );
  }

  if (loadingState) {
    return <PanelSkeleton rows={8} />;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4 pb-12" data-testid="client-setup-wizard">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="font-heading text-xl font-semibold">Client setup</h1>
          <p className="text-sm text-text-muted">{name || wizardState?.basics?.name}</p>
        </div>
        <Btn variant="ghost" className="text-xs" onClick={() => router.push("/clients")}>
          Exit
        </Btn>
      </div>

      <ProgressBar current={step} />

      {step === "about" && (
        <Panel className="p-4 space-y-3" data-testid="wizard-step-about">
          <SuggestionBanner
            visible={showSuggestion}
            onApply={applyWebsiteSuggestion}
            onDismiss={() => setShowSuggestion(false)}
          />
          <FormField label="Website URL for AI draft" name="websiteDraft">
            <div className="flex gap-2">
              <Input
                value={websiteDraftUrl}
                onChange={(e) => setWebsiteDraftUrl(e.target.value)}
                placeholder="https://client-website.in"
                data-testid="wizard-website-url"
              />
              <Btn
                variant="ghost"
                disabled={!websiteDraftUrl || suggestWebsite.isPending}
                onClick={() => suggestWebsite.mutate(websiteDraftUrl)}
                data-testid="wizard-ai-website"
              >
                {suggestWebsite.isPending ? "Drafting…" : "AI draft"}
              </Btn>
            </div>
          </FormField>
          <FormField label="One-liner pitch" name="oneLiner">
            <Input value={oneLiner} onChange={(e) => setOneLiner(e.target.value)} data-testid="wizard-one-liner" />
          </FormField>
          <FormField label="Description" name="description">
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={4}
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
            />
          </FormField>
          <FormField label="Mission" name="mission">
            <textarea
              value={mission}
              onChange={(e) => setMission(e.target.value)}
              rows={2}
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
            />
          </FormField>
        </Panel>
      )}

      {step === "offerings" && (
        <Panel className="p-4 space-y-3" data-testid="wizard-step-offerings">
          <Btn variant="ghost" className="text-xs" onClick={() => suggestOfferings.mutate()} disabled={suggestOfferings.isPending}>
            AI suggest offerings
          </Btn>
          {offerings.map((o, i) => (
            <div key={i} className="grid gap-2 rounded-card border border-border-hairline p-3 sm:grid-cols-2">
              <Input
                value={o.name}
                placeholder="Service name"
                onChange={(e) => {
                  const next = [...offerings];
                  next[i] = { ...o, name: e.target.value };
                  setOfferings(next);
                }}
              />
              <Input
                value={o.priceMin?.toString() || ""}
                placeholder="Min ₹"
                onChange={(e) => {
                  const next = [...offerings];
                  next[i] = { ...o, priceMin: Number(e.target.value) || undefined };
                  setOfferings(next);
                }}
              />
            </div>
          ))}
          <Btn variant="ghost" className="text-xs" onClick={() => setOfferings([...offerings, { name: "", description: "", currency: "INR" }])}>
            + Add offering
          </Btn>
        </Panel>
      )}

      {step === "audience" && (
        <Panel className="p-4 space-y-3" data-testid="wizard-step-audience">
          <Btn variant="ghost" className="text-xs" onClick={() => suggestAudience.mutate()} disabled={suggestAudience.isPending}>
            AI suggest audience
          </Btn>
          <FormField label="USPs (one per line)" name="usps">
            <textarea value={usps.join("\n")} onChange={(e) => setUsps(e.target.value.split("\n").filter(Boolean))} rows={3} className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm" />
          </FormField>
          <FormField label="Competitors (max 3)" name="competitors">
            <Input value={competitors.join(", ")} onChange={(e) => setCompetitors(e.target.value.split(",").map((s) => s.trim()).filter(Boolean).slice(0, 3))} />
          </FormField>
          <FormField label="Differentiator" name="differentiator">
            <textarea value={differentiator} onChange={(e) => setDifferentiator(e.target.value)} rows={2} className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm" />
          </FormField>
        </Panel>
      )}

      {step === "voice" && (
        <Panel className="p-4 space-y-3" data-testid="wizard-step-voice">
          <Btn variant="ghost" className="text-xs" onClick={() => suggestVoice.mutate()} disabled={suggestVoice.isPending}>
            AI suggest voice
          </Btn>
          <FormField label="Tone" name="tone">
            <Input value={tone} onChange={(e) => setTone(e.target.value)} data-testid="wizard-tone" />
          </FormField>
          <FormField label="Do say (comma-separated)" name="doSay">
            <Input value={doSay} onChange={(e) => setDoSay(e.target.value)} />
          </FormField>
          <FormField label="Don't say" name="dontSay">
            <Input value={dontSay} onChange={(e) => setDontSay(e.target.value)} />
          </FormField>
        </Panel>
      )}

      {step === "visuals" && (
        <Panel className="p-4 space-y-3" data-testid="wizard-step-visuals">
          <FormField label="Logo upload" name="logo">
            <input
              type="file"
              accept="image/*"
              disabled={uploading}
              onChange={(e) => e.target.files?.[0] && uploadAsset(e.target.files[0], "brand")}
              data-testid="wizard-logo-upload"
            />
          </FormField>
          <FormField label="Brand colors" name="colors">
            <div className="flex flex-wrap gap-3">
              {colors.map((c, i) => (
                <div key={i} className="flex items-center gap-2">
                  <input type="color" value={c.hex} onChange={(e) => {
                    const next = [...colors];
                    next[i] = { ...c, hex: e.target.value };
                    setColors(next);
                  }} />
                  <span className="text-xs">{c.name}</span>
                </div>
              ))}
            </div>
          </FormField>
          <FormField label="Photos / creatives" name="creatives">
            <input
              type="file"
              accept="image/*"
              multiple
              disabled={uploading}
              onChange={(e) => {
                Array.from(e.target.files || []).forEach((f) => uploadAsset(f, "creatives"));
              }}
            />
          </FormField>
        </Panel>
      )}

      {step === "goals" && (
        <Panel className="p-4 space-y-3" data-testid="wizard-step-goals">
          <FormField label="Marketing goals (one per line)" name="goals">
            <textarea value={goals} onChange={(e) => setGoals(e.target.value)} rows={4} className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm" data-testid="wizard-goals" />
          </FormField>
          <FormField label="Monthly budget (₹)" name="budget">
            <Input value={monthlyBudget} onChange={(e) => setMonthlyBudget(e.target.value)} type="number" />
          </FormField>
          <FormField label="Priority channels (comma-separated)" name="channels">
            <Input value={channels.join(", ")} onChange={(e) => setChannels(e.target.value.split(",").map((s) => s.trim()).filter(Boolean))} placeholder="Instagram Reels, WhatsApp, Google Business Profile" />
          </FormField>
        </Panel>
      )}

      {step === "connect" && (
        <Panel className="p-4 space-y-3" data-testid="wizard-step-connect">
          <p className="text-sm text-text-secondary">
            Connect Meta, Google Ads, WhatsApp Business, and email from Settings → Integrations.
            You can skip and finish later.
          </p>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={connectSkipped} onChange={(e) => setConnectSkipped(e.target.checked)} />
            Skip for now — I&apos;ll connect later
          </label>
          <Btn variant="ghost" className="text-xs" onClick={() => router.push("/settings?tab=integrations")}>
            Open integrations
          </Btn>
        </Panel>
      )}

      {step === "portal" && (
        <Panel className="p-4 space-y-3" data-testid="wizard-step-portal">
          <label className="flex items-center gap-2 text-sm mb-2">
            <input type="checkbox" checked={portalSkipped} onChange={(e) => setPortalSkipped(e.target.checked)} />
            Skip portal invite
          </label>
          {!portalSkipped && (
            <>
              <FormField label="Client user name" name="portalName">
                <Input value={portalName} onChange={(e) => setPortalName(e.target.value)} data-testid="wizard-portal-name" />
              </FormField>
              <FormField label="Email" name="portalEmail">
                <Input type="email" value={portalEmail} onChange={(e) => setPortalEmail(e.target.value)} data-testid="wizard-portal-email" />
              </FormField>
              <FormField label="Temporary password" name="portalPassword">
                <Input type="password" value={portalPassword} onChange={(e) => setPortalPassword(e.target.value)} />
              </FormField>
              <FormField label="Role" name="portalRole">
                <select value={portalRole} onChange={(e) => setPortalRole(e.target.value as "viewer" | "approver")} className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm">
                  <option value="approver">Approver — can approve posts & reports</option>
                  <option value="viewer">Viewer — read-only access</option>
                </select>
              </FormField>
            </>
          )}
        </Panel>
      )}

      {step === "review" && (
        <Panel className="p-4 space-y-3" data-testid="wizard-step-review">
          <div className="rounded-card border border-accent-royal/30 bg-accent-royal/5 p-4 text-sm space-y-2">
            <p><strong>Brand:</strong> {brandName || name}</p>
            <p><strong>Industry:</strong> {industry} · {city}</p>
            <p><strong>Pitch:</strong> {oneLiner || "—"}</p>
            <p><strong>Offerings:</strong> {offerings.length} services</p>
            <p><strong>Tone:</strong> {tone || "—"}</p>
            <p><strong>Goals:</strong> {goals.split("\n").filter(Boolean).length} listed</p>
            <p><strong>Channels:</strong> {channels.join(", ") || "—"}</p>
          </div>
          <p className="text-xs text-text-muted">
            On finish: client activates, starter content calendar seeds, and first AI daily briefing generates (proposals await your approval).
          </p>
        </Panel>
      )}

      <div className="flex flex-wrap gap-2 sticky bottom-4 rounded-card border border-border-hairline bg-navy-base/95 p-3 backdrop-blur">
        {STEPS.findIndex((s) => s.id === step) > 0 && (
          <Btn variant="ghost" onClick={goBack} data-testid="wizard-back">
            Back
          </Btn>
        )}
        <Btn
          onClick={() => handleSaveContinue()}
          disabled={saveStep.isPending || finishWizard.isPending || createClient.isPending}
          data-testid="wizard-save-continue"
        >
          {step === "review"
            ? finishWizard.isPending
              ? "Finishing…"
              : "Confirm & finish setup"
            : saveStep.isPending
              ? "Saving…"
              : "Save & continue"}
        </Btn>
      </div>
    </div>
  );
}
