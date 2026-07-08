"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Image from "next/image";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { usePermissions } from "@/hooks/use-permissions";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  Asset,
  BrandKit,
  BrandProfile,
  Client,
  FolderSummary,
  Paginated,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { TextAreaField, TextField } from "@/components/ui/form-field";
import { InlineEditField } from "@/components/ui/inline-edit-field";
import { FormSaveStatus } from "@/components/ui/form-layout";
import type { DraftStatus } from "@/hooks/use-form-draft";
import { urlOptional } from "@/lib/validation";
import { RunPageShell } from "@/components/run/run-page-shell";
import Link from "next/link";
import { cn } from "@/lib/cn";

const TABS = [
  "Basics",
  "About",
  "Offerings",
  "Positioning",
  "Goals",
  "Visuals",
] as const;

const EMPTY_PROFILE: BrandProfile = {
  offerings: [],
  personas: [],
  usps: [],
  competitors: [],
  languages: [],
  voice: { doSay: [], dontSay: [] },
  goals: { goals: [], priorityChannels: [] },
  featuredAssetIds: [],
};

function linesToList(text: string): string[] {
  return text
    .split("\n")
    .map((s) => s.trim())
    .filter(Boolean);
}

function listToLines(items: string[] | undefined): string {
  return (items ?? []).join("\n");
}

function TagInput({
  label,
  value,
  onChange,
  placeholder,
}: {
  label: string;
  value: string[];
  onChange: (v: string[]) => void;
  placeholder?: string;
}) {
  const [draft, setDraft] = useState("");
  return (
    <div className="space-y-2">
      <p className="text-xs font-medium text-text-secondary">{label}</p>
      <div className="flex flex-wrap gap-1">
        {value.map((tag) => (
          <span
            key={tag}
            className="inline-flex items-center gap-1 rounded-full bg-accent-royal/15 px-2 py-0.5 text-xs"
          >
            {tag}
            <button
              type="button"
              className="text-text-muted hover:text-status-red"
              onClick={() => onChange(value.filter((t) => t !== tag))}
              aria-label={`Remove ${tag}`}
            >
              ×
            </button>
          </span>
        ))}
      </div>
      <div className="flex gap-2">
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={placeholder}
          className="flex-1 rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
          onKeyDown={(e) => {
            if (e.key === "Enter" && draft.trim()) {
              e.preventDefault();
              if (!value.includes(draft.trim())) onChange([...value, draft.trim()]);
              setDraft("");
            }
          }}
        />
        <Btn
          variant="ghost"
          type="button"
          onClick={() => {
            if (draft.trim() && !value.includes(draft.trim())) {
              onChange([...value, draft.trim()]);
              setDraft("");
            }
          }}
        >
          Add
        </Btn>
      </div>
    </div>
  );
}

export function ClientProfilePage() {
  const { clientId } = useClient();
  const { canManage } = usePermissions();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);

  const [tab, setTab] = useState<(typeof TABS)[number]>("Basics");
  const [profile, setProfile] = useState<BrandProfile>(EMPTY_PROFILE);
  const [brandNotes, setBrandNotes] = useState("");
  const [uploadFolder, setUploadFolder] = useState("brand");
  const [uploadTags, setUploadTags] = useState("");
  const [draftStatus, setDraftStatus] = useState<DraftStatus>("idle");
  const [profileDirty, setProfileDirty] = useState(false);

  const { data: client, isLoading, isError, refetch } = useQuery({
    queryKey: ["client-profile", clientId],
    queryFn: async () => {
      const { data } = await api.get<Client>(`/clients/${clientId}`);
      return data;
    },
    enabled: !!clientId,
  });

  const { data: brandKit } = useQuery({
    queryKey: ["brand-kit", clientId],
    queryFn: async () => {
      const { data } = await api.get<BrandKit>("/brand-kits", { params: { clientId } });
      return data;
    },
    enabled: !!clientId,
  });

  const [kit, setKit] = useState<BrandKit | null>(null);

  const { data: assets, isLoading: assetsLoading } = useQuery({
    queryKey: ["profile-assets", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Asset>>("/assets", {
        params: { clientId, pageSize: 60 },
      });
      return data.items;
    },
    enabled: !!clientId && tab === "Visuals",
  });

  const { data: folders } = useQuery({
    queryKey: ["asset-folders", clientId],
    queryFn: async () => {
      const { data } = await api.get<FolderSummary[]>("/assets/folders", { params: { clientId } });
      return data;
    },
    enabled: !!clientId && tab === "Visuals",
  });

  useEffect(() => {
    if (client) {
      setProfile({ ...EMPTY_PROFILE, ...(client.brandProfile ?? {}) });
      setBrandNotes(client.brandNotes ?? "");
      setProfileDirty(false);
      try {
        const raw = localStorage.getItem(`novaro_draft_profile_${client._id}`);
        if (raw) {
          const draft = JSON.parse(raw) as { profile?: BrandProfile; brandNotes?: string };
          if (draft.profile) setProfile((p) => ({ ...p, ...draft.profile }));
          if (draft.brandNotes != null) setBrandNotes(draft.brandNotes);
        }
      } catch {
        /* ignore */
      }
    }
  }, [client]);

  useEffect(() => {
    if (!clientId || !canManage || !profileDirty) return;
    setDraftStatus("saving");
    const timer = setTimeout(() => {
      try {
        localStorage.setItem(
          `novaro_draft_profile_${clientId}`,
          JSON.stringify({ profile, brandNotes })
        );
        setDraftStatus("saved");
        setTimeout(() => setDraftStatus("idle"), 2200);
      } catch {
        setDraftStatus("idle");
      }
    }, 700);
    return () => clearTimeout(timer);
  }, [profile, brandNotes, clientId, canManage, profileDirty]);

  useEffect(() => {
    if (brandKit) setKit(brandKit);
  }, [brandKit]);

  const saveProfile = useMutation({
    mutationFn: async () => {
      const { data } = await api.patch<Client>(`/clients/${clientId}`, {
        brandNotes,
        brandProfile: profile,
      });
      return data;
    },
    onSuccess: () => {
      toast("Knowledge base saved", "success");
      try {
        localStorage.removeItem(`novaro_draft_profile_${clientId}`);
      } catch {
        /* ignore */
      }
      setProfileDirty(false);
      queryClient.invalidateQueries({ queryKey: ["client-profile", clientId] });
      queryClient.invalidateQueries({ queryKey: ["clients"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const saveKit = useMutation({
    mutationFn: async () => {
      if (!kit) return;
      const { data } = await api.put<BrandKit>("/brand-kits", kit, { params: { clientId } });
      return data;
    },
    onSuccess: () => {
      toast("Visual identity saved", "success");
      queryClient.invalidateQueries({ queryKey: ["brand-kit", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const uploadMutation = useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append("file", file);
      const { data } = await api.post<Asset>("/assets/upload", form, {
        params: { clientId, folder: uploadFolder, tags: uploadTags },
        headers: { "Content-Type": "multipart/form-data" },
      });
      return data;
    },
    onSuccess: () => {
      toast("Asset uploaded", "success");
      queryClient.invalidateQueries({ queryKey: ["profile-assets", clientId] });
      queryClient.invalidateQueries({ queryKey: ["asset-folders", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const analyzeMutation = useMutation({
    mutationFn: async (assetId: string) => {
      const { data } = await api.post<{ visionDescription: string }>(
        `/assets/${assetId}/analyze`
      );
      return data;
    },
    onSuccess: () => {
      toast("Vision analysis saved to asset", "success");
      queryClient.invalidateQueries({ queryKey: ["profile-assets", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const updateProfile = useCallback((patch: Partial<BrandProfile>) => {
    setProfile((p) => ({ ...p, ...patch }));
    setProfileDirty(true);
  }, []);

  const onFilePick = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (file) uploadMutation.mutate(file);
      e.target.value = "";
    },
    [uploadMutation]
  );

  if (!clientId) {
    return (
      <EmptyState
        title="Select a client"
        description="Choose a client from the switcher to edit their knowledge base."
      />
    );
  }

  if (isLoading) return <PanelSkeleton rows={10} data-testid="profile-loading" />;

  if (isError || !client) {
    return (
      <EmptyState
        title="Could not load client"
        description="Check your connection and try again."
        action={<Btn onClick={() => refetch()}>Retry</Btn>}
      />
    );
  }

  const displayName = profile.brandName || client.name;
  const completionHints = [
    profile.oneLiner,
    profile.description,
    (profile.offerings?.length ?? 0) > 0,
    (profile.personas?.length ?? 0) > 0,
    profile.voice?.tone,
  ].filter(Boolean).length;

  return (
    <RunPageShell
      testId="client-profile-page"
      title={displayName}
      subtitle={`Profile completeness: ${Math.round((completionHints / 5) * 100)}% · feeds every AI feature`}
      action={
        canManage ? (
          <div className="flex flex-wrap items-center gap-3">
            <FormSaveStatus status={draftStatus} />
            <Link href={`/clients/setup/${clientId}`}>
              <Btn variant="ghost">Setup wizard</Btn>
            </Link>
            <Btn
              disabled={saveProfile.isPending}
              onClick={() => saveProfile.mutate()}
              data-testid="save-profile-btn"
            >
              {saveProfile.isPending ? "Saving…" : "Save knowledge base"}
            </Btn>
          </div>
        ) : undefined
      }
      toolbar={
        <div className="flex gap-1 overflow-x-auto rounded-full border border-border-hairline bg-navy-deep/60 p-0.5">
          {TABS.map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={cn(
                "whitespace-nowrap rounded-full px-3 py-1.5 type-caption",
                tab === t ? "bg-accent-royal/20 text-text-primary" : "text-text-secondary"
              )}
            >
              {t}
            </button>
          ))}
        </div>
      }
    >

      {!canManage && (
        <p className="text-sm text-status-amber">Manager access required to edit this profile.</p>
      )}

      {tab === "Basics" && (
        <Panel title="Basics & contact" subtitle="Click any field to edit in place">
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField
              label="Legal name"
              name="legalName"
              value={profile.legalName ?? ""}
              disabled={!canManage}
              onChange={(e) => updateProfile({ legalName: e.target.value })}
            />
            <InlineEditField
              label="Brand name"
              value={profile.brandName ?? client.name}
              onSave={(v) => updateProfile({ brandName: v })}
              placeholder="How the brand appears in AI copy"
              disabled={!canManage}
              testId="inline-brand-name"
            />
            <InlineEditField
              label="City"
              value={profile.city ?? ""}
              onSave={(v) => updateProfile({ city: v })}
              placeholder="Ahmedabad"
              disabled={!canManage}
            />
            <InlineEditField
              label="Website"
              value={profile.website ?? ""}
              onSave={(v) => updateProfile({ website: v })}
              validate={urlOptional}
              type="url"
              placeholder="https://example.com"
              autoComplete="url"
              inputMode="url"
              disabled={!canManage}
            />
            <TextField
              label="Industry"
              name="industry"
              value={client.industry}
              disabled
              hint="Edit from Clients list"
            />
            <TextField
              label="Languages (comma-separated)"
              name="languages"
              value={(profile.languages ?? []).join(", ")}
              disabled={!canManage}
              onChange={(e) =>
                updateProfile({
                  languages: e.target.value.split(",").map((s) => s.trim()).filter(Boolean),
                })
              }
            />
          </div>
          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <TextField label="Email" name="email" value={client.contact?.email ?? ""} disabled />
            <TextField label="Phone" name="phone" value={client.contact?.phone ?? ""} disabled />
            <TextField
              label="WhatsApp"
              name="whatsapp"
              value={client.contact?.whatsapp ?? ""}
              disabled
            />
          </div>
        </Panel>
      )}

      {tab === "About" && (
        <Panel title="About the brand">
          <div className="space-y-4">
            <InlineEditField
              label="One-line pitch"
              value={profile.oneLiner ?? ""}
              onSave={(v) => updateProfile({ oneLiner: v })}
              placeholder="What you do in one sentence"
              hint="Used in AI strategist opening context"
              disabled={!canManage}
              testId="inline-one-liner"
            />
            <TextAreaField
              label="Full description"
              name="description"
              rows={4}
              value={profile.description ?? ""}
              disabled={!canManage}
              onChange={(e) => updateProfile({ description: e.target.value })}
            />
            <TextAreaField
              label="Mission"
              name="mission"
              rows={2}
              value={profile.mission ?? ""}
              disabled={!canManage}
              onChange={(e) => updateProfile({ mission: e.target.value })}
            />
            <TextAreaField
              label="Brand story"
              name="brandStory"
              rows={4}
              value={profile.brandStory ?? ""}
              disabled={!canManage}
              onChange={(e) => updateProfile({ brandStory: e.target.value })}
            />
            <div className="grid gap-4 sm:grid-cols-2">
              <TextField
                label="Founding year"
                name="foundingYear"
                type="number"
                value={profile.foundingYear ?? ""}
                disabled={!canManage}
                onChange={(e) =>
                  updateProfile({
                    foundingYear: e.target.value ? Number(e.target.value) : null,
                  })
                }
              />
              <TextField
                label="Team size"
                name="teamSize"
                value={profile.teamSize ?? ""}
                disabled={!canManage}
                onChange={(e) => updateProfile({ teamSize: e.target.value })}
              />
            </div>
            <TextAreaField
              label="Internal brand notes"
              name="brandNotes"
              rows={3}
              value={brandNotes}
              disabled={!canManage}
              onChange={(e) => {
                setBrandNotes(e.target.value);
                setProfileDirty(true);
              }}
              hint="Agency-only notes — not shown in client portal"
            />
          </div>
        </Panel>
      )}

      {tab === "Offerings" && (
        <div className="space-y-4">
          <Panel
            title="Products & services"
            subtitle="AI uses these for ad copy, email, and funnel suggestions"
          >
            {(profile.offerings ?? []).length === 0 && (
              <p className="text-sm text-text-muted mb-4">No offerings yet — add your first service.</p>
            )}
            <div className="space-y-4">
              {(profile.offerings ?? []).map((o, i) => (
                <div
                  key={i}
                  className="rounded-card border border-border-hairline p-4 space-y-3"
                >
                  <div className="flex justify-between">
                    <p className="text-xs text-text-muted">Offering {i + 1}</p>
                    {canManage && (
                      <button
                        type="button"
                        className="text-xs text-status-red"
                        onClick={() =>
                          updateProfile({
                            offerings: profile.offerings?.filter((_, j) => j !== i),
                          })
                        }
                      >
                        Remove
                      </button>
                    )}
                  </div>
                  <TextField
                    label="Name"
                    name={`offering-${i}-name`}
                    value={o.name}
                    disabled={!canManage}
                    onChange={(e) => {
                      const next = [...(profile.offerings ?? [])];
                      next[i] = { ...next[i], name: e.target.value };
                      updateProfile({ offerings: next });
                    }}
                  />
                  <TextAreaField
                    label="Description"
                    name={`offering-${i}-desc`}
                    rows={2}
                    value={o.description ?? ""}
                    disabled={!canManage}
                    onChange={(e) => {
                      const next = [...(profile.offerings ?? [])];
                      next[i] = { ...next[i], description: e.target.value };
                      updateProfile({ offerings: next });
                    }}
                  />
                  <div className="grid grid-cols-2 gap-3">
                    <TextField
                      label="Price min (₹)"
                      name={`offering-${i}-min`}
                      type="number"
                      value={o.priceMin ?? ""}
                      disabled={!canManage}
                      onChange={(e) => {
                        const next = [...(profile.offerings ?? [])];
                        next[i] = {
                          ...next[i],
                          priceMin: e.target.value ? Number(e.target.value) : null,
                        };
                        updateProfile({ offerings: next });
                      }}
                    />
                    <TextField
                      label="Price max (₹)"
                      name={`offering-${i}-max`}
                      type="number"
                      value={o.priceMax ?? ""}
                      disabled={!canManage}
                      onChange={(e) => {
                        const next = [...(profile.offerings ?? [])];
                        next[i] = {
                          ...next[i],
                          priceMax: e.target.value ? Number(e.target.value) : null,
                        };
                        updateProfile({ offerings: next });
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
            {canManage && (
              <Btn
                variant="ghost"
                className="mt-4"
                onClick={() =>
                  updateProfile({
                    offerings: [...(profile.offerings ?? []), { name: "", currency: "INR" }],
                  })
                }
              >
                + Add offering
              </Btn>
            )}
          </Panel>

          <Panel title="Target personas">
            {(profile.personas ?? []).length === 0 && (
              <p className="text-sm text-text-muted mb-4">Define who this client sells to.</p>
            )}
            <div className="space-y-4">
              {(profile.personas ?? []).map((p, i) => (
                <div
                  key={i}
                  className="rounded-card border border-border-hairline p-4 space-y-3"
                >
                  <div className="flex justify-between">
                    <p className="text-xs text-text-muted">Persona {i + 1}</p>
                    {canManage && (
                      <button
                        type="button"
                        className="text-xs text-status-red"
                        onClick={() =>
                          updateProfile({
                            personas: profile.personas?.filter((_, j) => j !== i),
                          })
                        }
                      >
                        Remove
                      </button>
                    )}
                  </div>
                  <TextField
                    label="Name"
                    name={`persona-${i}`}
                    value={p.name ?? ""}
                    disabled={!canManage}
                    onChange={(e) => {
                      const next = [...(profile.personas ?? [])];
                      next[i] = { ...next[i], name: e.target.value };
                      updateProfile({ personas: next });
                    }}
                  />
                  <TextAreaField
                    label="Description"
                    name={`persona-desc-${i}`}
                    rows={2}
                    value={p.description ?? ""}
                    disabled={!canManage}
                    onChange={(e) => {
                      const next = [...(profile.personas ?? [])];
                      next[i] = { ...next[i], description: e.target.value };
                      updateProfile({ personas: next });
                    }}
                  />
                  <TextAreaField
                    label="Pain points (one per line)"
                    name={`persona-pain-${i}`}
                    rows={2}
                    value={listToLines(p.painPoints)}
                    disabled={!canManage}
                    onChange={(e) => {
                      const next = [...(profile.personas ?? [])];
                      next[i] = { ...next[i], painPoints: linesToList(e.target.value) };
                      updateProfile({ personas: next });
                    }}
                  />
                </div>
              ))}
            </div>
            {canManage && (
              <Btn
                variant="ghost"
                className="mt-4"
                onClick={() =>
                  updateProfile({ personas: [...(profile.personas ?? []), { painPoints: [] }] })
                }
              >
                + Add persona
              </Btn>
            )}
          </Panel>
        </div>
      )}

      {tab === "Positioning" && (
        <Panel title="Positioning & voice">
          <div className="space-y-4">
            <TextAreaField
              label="USPs (one per line)"
              name="usps"
              rows={3}
              value={listToLines(profile.usps)}
              disabled={!canManage}
              onChange={(e) => updateProfile({ usps: linesToList(e.target.value) })}
            />
            <TextAreaField
              label="Top competitors (max 3, one per line)"
              name="competitors"
              rows={3}
              value={listToLines(profile.competitors)}
              disabled={!canManage}
              onChange={(e) => updateProfile({ competitors: linesToList(e.target.value).slice(0, 3) })}
            />
            <TextAreaField
              label="What makes them different"
              name="differentiator"
              rows={3}
              value={profile.differentiator ?? ""}
              disabled={!canManage}
              onChange={(e) => updateProfile({ differentiator: e.target.value })}
            />
            <TextField
              label="Brand tone"
              name="tone"
              value={profile.voice?.tone ?? ""}
              disabled={!canManage}
              placeholder="e.g. friendly, premium, playful"
              onChange={(e) =>
                updateProfile({ voice: { ...profile.voice, tone: e.target.value } })
              }
            />
            {canManage ? (
              <>
                <TagInput
                  label="Do say"
                  value={profile.voice?.doSay ?? []}
                  onChange={(doSay) =>
                    updateProfile({ voice: { ...profile.voice, doSay } })
                  }
                  placeholder="Add phrase and press Enter"
                />
                <TagInput
                  label="Don't say"
                  value={profile.voice?.dontSay ?? []}
                  onChange={(dontSay) =>
                    updateProfile({ voice: { ...profile.voice, dontSay } })
                  }
                  placeholder="Words to avoid"
                />
              </>
            ) : (
              <p className="text-sm text-text-muted">Voice guidelines are manager-editable only.</p>
            )}
          </div>
        </Panel>
      )}

      {tab === "Goals" && (
        <Panel title="Marketing goals & budget">
          <div className="space-y-4">
            <TextAreaField
              label="Current marketing goals (one per line)"
              name="goals"
              rows={4}
              value={listToLines(profile.goals?.goals)}
              disabled={!canManage}
              onChange={(e) =>
                updateProfile({
                  goals: { ...profile.goals, goals: linesToList(e.target.value) },
                })
              }
            />
            <TextField
              label="Monthly marketing budget (₹)"
              name="monthlyBudgetInr"
              type="number"
              value={profile.goals?.monthlyBudgetInr ?? ""}
              disabled={!canManage}
              onChange={(e) =>
                updateProfile({
                  goals: {
                    ...profile.goals,
                    monthlyBudgetInr: e.target.value ? Number(e.target.value) : null,
                  },
                })
              }
            />
            <TextAreaField
              label="Priority channels (one per line)"
              name="priorityChannels"
              rows={3}
              value={listToLines(profile.goals?.priorityChannels)}
              disabled={!canManage}
              onChange={(e) =>
                updateProfile({
                  goals: {
                    ...profile.goals,
                    priorityChannels: linesToList(e.target.value),
                  },
                })
              }
              hint="e.g. Instagram Reels, Google Ads, WhatsApp broadcasts"
            />
          </div>
        </Panel>
      )}

      {tab === "Visuals" && (
        <div className="space-y-4">
          <Panel title="Brand kit" subtitle="Colors, fonts, logos — synced to AI context">
            {kit && (
              <div className="space-y-4">
                <TextAreaField
                  label="Voice summary (legacy brand kit)"
                  name="kitVoice"
                  rows={2}
                  value={kit.voice}
                  disabled={!canManage}
                  onChange={(e) => setKit({ ...kit, voice: e.target.value })}
                />
                <div className="grid gap-3 sm:grid-cols-3">
                  {kit.colors.map((c, i) => (
                    <div key={i} className="flex items-center gap-2">
                      <input
                        type="color"
                        value={c.hex}
                        disabled={!canManage}
                        onChange={(e) => {
                          const colors = [...kit.colors];
                          colors[i] = { ...colors[i], hex: e.target.value };
                          setKit({ ...kit, colors });
                        }}
                        className="h-8 w-8 cursor-pointer rounded border-0"
                      />
                      <input
                        value={c.name}
                        disabled={!canManage}
                        onChange={(e) => {
                          const colors = [...kit.colors];
                          colors[i] = { ...colors[i], name: e.target.value };
                          setKit({ ...kit, colors });
                        }}
                        className="flex-1 rounded-card border border-border-hairline bg-navy-deep/60 px-2 py-1 text-sm"
                      />
                    </div>
                  ))}
                </div>
                {canManage && (
                  <Btn disabled={saveKit.isPending} onClick={() => saveKit.mutate()}>
                    Save brand kit
                  </Btn>
                )}
              </div>
            )}
          </Panel>

          <Panel title="Photo & creative library">
            <div className="flex flex-wrap gap-2 mb-4">
              <select
                value={uploadFolder}
                onChange={(e) => setUploadFolder(e.target.value)}
                className="rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                disabled={!canManage}
              >
                <option value="brand">brand</option>
                <option value="products">products</option>
                <option value="team">team</option>
                <option value="creatives">creatives</option>
                {(folders ?? []).map((f) => (
                  <option key={f.folder} value={f.folder}>
                    {f.folder}
                  </option>
                ))}
              </select>
              <input
                value={uploadTags}
                onChange={(e) => setUploadTags(e.target.value)}
                placeholder="Tags (comma-separated)"
                className="rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                disabled={!canManage}
              />
              <input ref={fileRef} type="file" accept="image/*,video/*" className="hidden" onChange={onFilePick} />
              {canManage && (
                <Btn onClick={() => fileRef.current?.click()} disabled={uploadMutation.isPending}>
                  Upload
                </Btn>
              )}
            </div>

            {assetsLoading ? (
              <PanelSkeleton rows={4} />
            ) : !assets?.length ? (
              <EmptyState
                title="No assets yet"
                description="Upload logos, product photos, team shots, or past creatives."
                action={
                  canManage ? (
                    <Btn onClick={() => fileRef.current?.click()}>Upload first asset</Btn>
                  ) : undefined
                }
              />
            ) : (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {assets.map((asset) => (
                  <div
                    key={asset._id}
                    className="rounded-card border border-border-hairline overflow-hidden"
                  >
                    {asset.type === "image" ? (
                      <Image
                        src={asset.thumbnailUrl || asset.url}
                        alt={asset.name}
                        width={400}
                        height={144}
                        unoptimized
                        className="h-36 w-full object-cover bg-navy-deep"
                      />
                    ) : (
                      <div className="h-36 flex items-center justify-center bg-navy-deep text-text-muted text-sm">
                        {asset.type.toUpperCase()}
                      </div>
                    )}
                    <div className="p-3 space-y-2">
                      <p className="text-sm font-medium truncate">{asset.name}</p>
                      <p className="text-[10px] text-text-muted capitalize">
                        {asset.folder} · {(asset.tags ?? []).join(", ") || "no tags"}
                      </p>
                      {asset.visionDescription ? (
                        <p className="text-xs text-text-secondary line-clamp-4">
                          {asset.visionDescription}
                        </p>
                      ) : asset.type === "image" && canManage ? (
                        <Btn
                          variant="ghost"
                          className="text-xs w-full"
                          disabled={analyzeMutation.isPending}
                          onClick={() => analyzeMutation.mutate(asset._id)}
                        >
                          Analyze with AI
                        </Btn>
                      ) : (
                        <p className="text-xs text-text-muted">No vision analysis yet</p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </div>
      )}
    </RunPageShell>
  );
}
