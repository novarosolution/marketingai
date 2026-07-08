import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/crm/deals-page"), "DealsPage");

export default function Route() {
  return <Page />;
}
