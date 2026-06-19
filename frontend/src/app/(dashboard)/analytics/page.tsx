import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/analytics/analytics-page"), "AnalyticsPage");

export default function Route() {
  return <Page />;
}
