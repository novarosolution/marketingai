import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/billing/billing-page"), "BillingPage");

export default function Route() {
  return <Page />;
}
