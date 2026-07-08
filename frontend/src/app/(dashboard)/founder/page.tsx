import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(
  () => import("@/components/founder/founder-dashboard-page"),
  "FounderDashboardPage"
);

export default function Route() {
  return <Page />;
}
