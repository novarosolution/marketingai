import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/reports/reports-page"), "ReportsPage");

export default function Route() {
  return <Page />;
}
