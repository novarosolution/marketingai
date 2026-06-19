import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/dashboards/dashboard-builder-page"), "DashboardBuilderPage");

export default function Route() {
  return <Page />;
}
