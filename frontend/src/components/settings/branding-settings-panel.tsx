"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { AgencyBranding } from "@/contexts/agency-branding-context";
import { applyBrandingPreview } from "@/contexts/agency-branding-context";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { useToast, getErrorMessage } from "@/contexts/toast-context";

type Draft = AgencyBranding;

function ColorInput({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <label className="block space-y-1">
      <span className="type-label text-text-muted">{label}</span>
      <div className="flex items-center gap-2">
        <input
          type="color"
          value={value.startsWith("#") ? value : "#2a6bff"}
          onChange={(e) => onChange(e.target.value)}
          className="h-9 w-12 cursor-pointer rounded border border-border-hairline bg-transparent"
        />
        <input
          type="text"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="flex-1 rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 type-body font-mono text-text-primary"
          placeholder="#2a6bff"
        />
      </div>
    </label>
  );
}

function PreviewMock({ draft }: { draft: Draft }) {
  return (
    <div
      className="overflow-hidden rounded-card border border-border-hairline"
      data-testid="branding-preview"
    >
      <div
        className="flex items-center gap-3 px-4 py-3"
        style={{ background: `linear-gradient(120deg, ${draft.accentColor}22, ${draft.primaryColor}33)` }}
      >
        {draft.logoDarkUrl ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={draft.logoDarkUrl} alt="" className="h-8 max-w-[120px] object-contain" />
        ) : (
          <div
            className="flex h-8 w-8 items-center justify-center rounded font-heading text-xs font-bold text-white"
            style={{ background: draft.primaryColor }}
          >
            {(draft.productName || "A").charAt(0)}
          </div>
        )}
        <span className="font-heading font-semibold" style={{ color: draft.primaryColor }}>
          {draft.productName || "Your product"}
        </span>
      </div>
      <div className="space-y-3 bg-navy-deep p-4">
        <div className="rounded-card border border-border-hairline p-3">
          <p className="text-xs text-text-muted">Sidebar nav item</p>
          <p className="mt-1 text-sm font-medium" style={{ color: draft.primaryColor }}>
            Dashboard
          </p>
        </div>
        <button
          type="button"
          className="w-full rounded-card py-2 text-sm font-semibold text-navy-deep"
          style={{ background: `linear-gradient(120deg, ${draft.accentColor}, ${draft.primaryColor})` }}
        >
          Primary action
        </button>
        <div className="rounded border border-border-hairline bg-[#f4f6fa] p-3 type-caption text-[#334155]">
          <p style={{ color: draft.primaryColor, fontWeight: 600 }}>Email header preview</p>
          <p className="mt-2">Campaign content area…</p>
          <p className="mt-3 border-t border-[#cbd5e1] pt-2 type-micro text-[#64748b]">
            Sent via {draft.productName}
            {draft.supportEmail ? ` · ${draft.supportEmail}` : ""}
          </p>
        </div>
      </div>
    </div>
  );
}

export function BrandingSettingsPanel() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);
  const [uploadKind, setUploadKind] = useState<"logo_light" | "logo_dark" | "favicon">("logo_dark");
  const [draft, setDraft] = useState<Draft | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["agency-branding"],
    queryFn: async () => {
      const { data: b } = await api.get<AgencyBranding>("/settings/branding");
      return b;
    },
  });

  useEffect(() => {
    if (data && !draft) setDraft(data);
  }, [data, draft]);

  useEffect(() => {
    if (draft) applyBrandingPreview(draft);
  }, [draft]);

  const save = useMutation({
    mutationFn: async (payload: Partial<Draft>) => {
      const { data: saved } = await api.put<AgencyBranding>("/settings/branding", payload);
      return saved;
    },
    onSuccess: (saved) => {
      setDraft(saved);
      queryClient.setQueryData(["agency-branding"], saved);
      toast("Branding saved", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const upload = useMutation({
    mutationFn: async ({ file, kind }: { file: File; kind: string }) => {
      const form = new FormData();
      form.append("file", file);
      const { data } = await api.post<{ url: string; kind: string }>(
        `/settings/branding/upload?kind=${kind}`,
        form,
        { headers: { "Content-Type": "multipart/form-data" } }
      );
      return data;
    },
    onSuccess: ({ url, kind }) => {
      if (!draft) return;
      const key =
        kind === "logo_light" ? "logoLightUrl" : kind === "favicon" ? "faviconUrl" : "logoDarkUrl";
      setDraft({ ...draft, [key]: url });
      toast("Uploaded", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const pickFile = useCallback((kind: typeof uploadKind) => {
    setUploadKind(kind);
    fileRef.current?.click();
  }, []);

  if (isLoading || !draft) {
    return <Panel title="White-label branding">Loading…</Panel>;
  }

  const patch = (partial: Partial<Draft>) => setDraft({ ...draft, ...partial });

  return (
    <div className="space-y-6" data-testid="branding-settings">
      <input
        ref={fileRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) upload.mutate({ file: f, kind: uploadKind });
          e.target.value = "";
        }}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title="Agency brand" subtitle="Your product identity across the app, emails, and PDFs">
          <div className="space-y-4">
            <label className="block space-y-1">
              <span className="text-xs text-text-muted">Product name</span>
              <input
                value={draft.productName}
                onChange={(e) => patch({ productName: e.target.value })}
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                data-testid="branding-product-name"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-xs text-text-muted">Support email</span>
              <input
                type="email"
                value={draft.supportEmail}
                onChange={(e) => patch({ supportEmail: e.target.value })}
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <ColorInput
                label="Primary color"
                value={draft.primaryColor}
                onChange={(v) => patch({ primaryColor: v })}
              />
              <ColorInput
                label="Accent color"
                value={draft.accentColor}
                onChange={(v) => patch({ accentColor: v })}
              />
            </div>
            <div className="flex flex-wrap gap-2">
              <Btn type="button" variant="ghost" onClick={() => pickFile("logo_dark")}>
                Upload logo (dark UI)
              </Btn>
              <Btn type="button" variant="ghost" onClick={() => pickFile("logo_light")}>
                Upload logo (light)
              </Btn>
              <Btn type="button" variant="ghost" onClick={() => pickFile("favicon")}>
                Upload favicon
              </Btn>
            </div>
            {(draft.logoDarkUrl || draft.logoLightUrl) && (
              <p className="text-xs text-text-muted break-all">
                Logo: {draft.logoDarkUrl || draft.logoLightUrl}
              </p>
            )}
          </div>
        </Panel>

        <Panel title="Live preview" subtitle="Updates as you edit — save to persist">
          <PreviewMock draft={draft} />
        </Panel>
      </div>

      <Panel title="Email sender identity">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block space-y-1">
            <span className="text-xs text-text-muted">From name</span>
            <input
              value={draft.emailFromName}
              onChange={(e) => patch({ emailFromName: e.target.value })}
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
            />
          </label>
          <label className="block space-y-1">
            <span className="text-xs text-text-muted">From address (verified domain)</span>
            <input
              value={draft.emailFromAddress}
              onChange={(e) => patch({ emailFromAddress: e.target.value })}
              placeholder="billing@yourdomain.com"
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
            />
          </label>
        </div>
        <p className="mt-3 text-xs text-text-muted">
          Effective sender: <span className="font-mono">{draft.emailFromEffective}</span>
        </p>
      </Panel>

      <Panel title="Custom portal domain" subtitle="Optional — portal & public pages on your domain">
        <label className="block space-y-1">
          <span className="text-xs text-text-muted">Domain (e.g. portal.youragency.com)</span>
          <input
            value={draft.portalCustomDomain}
            onChange={(e) => patch({ portalCustomDomain: e.target.value.toLowerCase() })}
            className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm font-mono"
          />
        </label>
        {draft.portalCustomDomain && (
          <div className="mt-4 space-y-2">
            <p className="text-xs font-medium text-text-secondary">DNS records to add</p>
            {(draft.dnsRecords || []).map((rec) => (
              <div
                key={`${rec.type}-${rec.name}`}
                className="rounded-card border border-border-hairline bg-navy-deep/40 p-3 font-mono text-xs"
              >
                <span className="text-accent-cyan">{rec.type}</span> {rec.name} → {rec.value}
                {rec.purpose && (
                  <p className="mt-1 font-sans text-text-muted">{rec.purpose}</p>
                )}
              </div>
            ))}
            <label className="mt-2 flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={draft.portalCustomDomainVerified}
                onChange={(e) => patch({ portalCustomDomainVerified: e.target.checked })}
              />
              Domain verified in DNS
            </label>
          </div>
        )}
        <p className="mt-3 text-xs text-text-muted">
          Per-client domains can also be set on each client&apos;s portal settings. Default app URL
          continues to work when no custom domain is configured.
        </p>
      </Panel>

      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={draft.hideVendorBranding}
          onChange={(e) => patch({ hideVendorBranding: e.target.checked })}
        />
        Hide vendor/tooling names on client-facing surfaces
      </label>

      <div className="flex gap-3">
        <Btn
          data-testid="branding-save"
          disabled={save.isPending}
          onClick={() =>
            save.mutate({
              productName: draft.productName,
              supportEmail: draft.supportEmail,
              logoLightUrl: draft.logoLightUrl,
              logoDarkUrl: draft.logoDarkUrl,
              faviconUrl: draft.faviconUrl,
              primaryColor: draft.primaryColor,
              accentColor: draft.accentColor,
              emailFromName: draft.emailFromName,
              emailFromAddress: draft.emailFromAddress,
              portalCustomDomain: draft.portalCustomDomain,
              portalCustomDomainVerified: draft.portalCustomDomainVerified,
              hideVendorBranding: draft.hideVendorBranding,
            })
          }
        >
          {save.isPending ? "Saving…" : "Save branding"}
        </Btn>
        <Btn
          variant="ghost"
          onClick={() => data && setDraft(data)}
        >
          Reset preview
        </Btn>
      </div>
    </div>
  );
}
