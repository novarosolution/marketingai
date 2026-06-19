"use client";

import { getApiBase } from "@/lib/api-base";

export default function PublicReportPage({ params }: { params: { token: string } }) {
  const pdfUrl = `${getApiBase()}/api/public/reports/${params.token}/pdf`;

  return (
    <div className="min-h-screen bg-navy-deep flex flex-col items-center justify-center p-6">
      <div className="glass-card max-w-lg w-full p-8 text-center space-y-4">
        <h1 className="font-heading text-xl font-semibold text-text-primary">
          Performance Report
        </h1>
        <p className="text-sm text-text-muted">
          White-label report shared by your marketing team.
        </p>
        <a
          href={pdfUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center justify-center rounded-card bg-accent-gradient px-6 py-3 font-heading text-sm font-medium text-navy-deep"
        >
          View PDF Report
        </a>
      </div>
    </div>
  );
}
