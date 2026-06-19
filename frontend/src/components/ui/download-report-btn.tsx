"use client";

import { useState } from "react";
import { Btn } from "@/components/ui/btn";
import { useToast, getErrorMessage } from "@/contexts/toast-context";

import { apiUrl } from "@/lib/api-base";
import { authHeaders } from "@/lib/auth-token";

export function DownloadReportBtn({
  clientId,
  clientName,
  range = "30d",
  className,
}: {
  clientId: string;
  clientName: string;
  range?: string;
  className?: string;
}) {
  const { toast } = useToast();
  const [loading, setLoading] = useState(false);

  const download = async () => {
    setLoading(true);
    try {
      const res = await fetch(
        apiUrl(`/api/reports/${clientId}/pdf?range=${range}`),
        { credentials: "include", headers: authHeaders() }
      );
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Download failed" }));
        throw new Error(typeof err.detail === "string" ? err.detail : "Download failed");
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `novaro-report-${clientName.replace(/\s+/g, "-").toLowerCase()}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
      toast("Report downloaded", "success");
    } catch (e) {
      toast(getErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Btn
      variant="ghost"
      className={className}
      loading={loading}
      disabled={loading}
      onClick={download}
      aria-label={`Download PDF report for ${clientName}`}
    >
      {loading ? "Generating…" : "Download report"}
    </Btn>
  );
}
