import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/studio/studio-page"), "StudioPage");

export default function Route() {
  return <Page />;
}
