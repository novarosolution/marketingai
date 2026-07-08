import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/agency/agency-dashboard-page"), "AgencyDashboardPage");

export default function Route() {
  return <Page />;
}
