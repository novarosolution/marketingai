import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/strategist/strategist-page"), "StrategistPage");

export default function Route() {
  return <Page />;
}
