import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/seo/seo-page"), "SeoPage");

export default function Route() {
  return <Page />;
}
