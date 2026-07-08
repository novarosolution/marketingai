"use client";

import { useEffect } from "react";
import { OfflineBanner } from "./offline-banner";
import { InstallPrompt } from "./install-prompt";
import { useOfflineSync } from "@/hooks/use-offline";
import { useQueryClient } from "@tanstack/react-query";

export function PwaProvider({ children }: { children: React.ReactNode }) {
  const qc = useQueryClient();
  useOfflineSync(() => {
    qc.invalidateQueries();
  });

  useEffect(() => {
    if (typeof window === "undefined" || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js").catch(() => {
      /* dev or unsupported */
    });
  }, []);

  return (
    <>
      <OfflineBanner />
      {children}
      <InstallPrompt />
    </>
  );
}
