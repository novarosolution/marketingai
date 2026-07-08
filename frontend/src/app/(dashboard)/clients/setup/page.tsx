import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(
  () => import("@/components/clients/client-setup-wizard-page"),
  "ClientSetupWizardPage"
);

export default function Route() {
  return <Page />;
}
