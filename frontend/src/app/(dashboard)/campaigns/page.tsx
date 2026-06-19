import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/campaigns/campaigns-page"), "CampaignsPage");

export default function Route() {
  return <Page />;
}
