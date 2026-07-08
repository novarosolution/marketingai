"use client";

import { use } from "react";
import { ClientSetupWizardPage } from "@/components/clients/client-setup-wizard-page";

export default function ClientSetupWizardIdRoute({
  params,
}: {
  params: Promise<{ clientId: string }>;
}) {
  const { clientId } = use(params);
  return <ClientSetupWizardPage clientId={clientId} />;
}
