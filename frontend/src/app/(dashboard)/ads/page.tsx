import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/ads/ads-page"), "AdsPage");

export default function Route() {
  return <Page />;
}
