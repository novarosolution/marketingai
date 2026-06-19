import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/funnels/funnels-page"), "FunnelsPage");

export default function Route() {
  return <Page />;
}
