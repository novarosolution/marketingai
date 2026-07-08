import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/email/email-campaigns-page"), "EmailCampaignsPage");

export default function Route() {
  return <Page />;
}
