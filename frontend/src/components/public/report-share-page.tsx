"use client";

import { useEffect, useState } from "react";
import { publicFetch } from "@/lib/public-api";
import { getApiBase } from "@/lib/api-base";
import type { PublicReportInfo } from "@/lib/types";
import { PublicPageShell } from "@/components/public/public-page-shell";
import { Btn } from "@/components/ui/btn";
import type { PublicBrandingBundle } from "@/lib/public-branding";

export function ReportSharePage({ token }: { token: string }) {
  const [info, setInfo] = useState<PublicReportInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    publicFetch<PublicReportInfo>(`/reports/${token}`)
      .then(setInfo)
      .catch((e: Error) => setError(e.message || "Report not found"))
      .finally(() => setLoading(false));
  }, [token]);

  const branding: PublicBrandingBundle | null = info
    ? {
        brandName: info.brandName,
        logoUrl: info.logoUrl || "",
        primaryColor: info.primaryColor || "#2a6bff",
        accentColor: info.accentColor || "#22d3ff",
        hideVendorBranding: info.hideVendorBranding,
      }
    : null;

  const pdfUrl = `${getApiBase()}/api/public/reports/${token}/pdf`;
  const rangeLabel =
    info?.range === "7d"
      ? "last 7 days"
      : info?.range === "90d"
        ? "last 90 days"
        : "last 30 days";

  return (
    <PublicPageShell
      branding={branding}
      title={info?.title}
      subtitle={info ? `${info.brandName} · ${rangeLabel}` : undefined}
      loading={loading}
      error={error}
      testId="public-report-page"
      narrow
      footer={false}
    >
      {info && (
        <div className="rounded-card-lg border border-border-hairline bg-navy-base/60 p-8 text-center space-y-5 shadow-glow">
          <div
            className="mx-auto flex h-16 w-16 items-center justify-center rounded-card text-2xl"
            style={{
              background: `${info.primaryColor || "#2a6bff"}22`,
              color: info.primaryColor || "#2a6bff",
            }}
            aria-hidden
          >
            📊
          </div>
          <div>
            <h1 className="font-heading text-xl font-semibold">{info.title}</h1>
            <p className="mt-2 text-sm text-text-secondary">
              Your marketing performance for the {rangeLabel}, prepared for{" "}
              <strong className="text-text-primary">{info.brandName}</strong>.
            </p>
          </div>
          <a href={pdfUrl} target="_blank" rel="noopener noreferrer" className="inline-block">
            <Btn size="lg" data-testid="report-view-pdf">
              View report (PDF)
            </Btn>
          </a>
          <p className="text-[11px] text-text-muted">
            Read-only · opens in a new tab
          </p>
          {info.expiresAt && (
            <p className="text-[10px] text-text-muted">
              Link expires {new Date(info.expiresAt).toLocaleDateString()}
            </p>
          )}
        </div>
      )}
    </PublicPageShell>
  );
}
